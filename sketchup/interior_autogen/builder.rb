#-----------------------------------------------------------------------------
# builder.rb - mesin pembangun model dari spec.
#
# Urutan kerja per level:
#   1. dinding  : volume solid + bukaan dipotong (boolean). Kalau SketchUp gagal
#                 membuat solid / versi tidak mendukung subtract, otomatis
#                 jatuh ke mode "segmented faces" (tanpa boolean) - hasil visual
#                 sama, hanya bukan volume tertutup.
#   2. lantai   : face per ruang + material sesuai floor_finish
#   3. plafon   : face per ruang pada ketinggian plafon
#   4. furnitur : komponen parametrik, diposisikan & dirotasi sesuai spec
#   5. dimensi  : rantai dimensi + dimensi total (opsional)
#
# Semua grup diberi attribute dictionary "AutoGen" (lihat ifc_tagger.rb) supaya
# bisa dilacak balik ke baris BOQ dan ke kelas IFC.
#-----------------------------------------------------------------------------

module InteriorAutoGen
  module Dict
    AUTOGEN = 'AutoGen'.freeze
    IFC     = 'IFC 2x3'.freeze
  end

  class Builder
    attr_reader :log, :stats

    def initialize(model, spec, options = {})
      @model   = model
      @spec    = spec
      @options = { dimensions: true, furniture: true, floors: true, ceilings: true,
                   stairs: true, wall_skins: false }.merge(options)
      @log     = []
      @stats   = { walls: 0, walls_fallback: 0, openings: 0, floors: 0, ceilings: 0,
                  furniture: 0, dimensions: 0, skipped: 0, stairs: 0, wall_skins: 0 }
      @dim_layer = layer('AUTOGEN-DIMENSI')
      @fur_layer = layer('AUTOGEN-FURNITUR')
      @wall_layer = layer('AUTOGEN-DINDING')
      @stair_layer = layer('AUTOGEN-TANGGA')
    end

    def layer(name)
      @model.layers[name] || @model.layers.add(name)
    end

    # ---------------------------------------------------------------- run ----
    def run
      @model.start_operation('AutoGen: bangun model dari spec', true)
      begin
        @spec.level_list.each do |level|
          root = @model.entities.add_group
          root.name = "AUTOGEN-#{level['id']}"
          root.layer = @wall_layer
          root.set_attribute(Dict::AUTOGEN, 'level', level['id'])
          root.set_attribute(Dict::AUTOGEN, 'kind', 'level_container')
          build_level(level, root)
        end
        @model.commit_operation
        log << "Model selesai: #{@stats.inspect}"
      rescue StandardError => e
        @model.abort_operation
        log << "GAGAL: #{e.message}"
        raise e
      end
      self
    end

    def build_level(level, root)
      base_z = @spec.elevation(level['id'])
      @spec.walls_of(level['id']).each { |w| build_wall(w, root, base_z) }
      @spec.walls_of(level['id']).each { |w| build_opening_elements(w, root, base_z) }
      build_stairs(level, root, base_z)    if @options[:stairs]
      build_floors(level, root, base_z)    if @options[:floors]
      build_ceilings(level, root, base_z)  if @options[:ceilings]
      build_wall_skins(level, root, base_z) if @options[:wall_skins]
      build_furniture(level, root, base_z) if @options[:furniture]
      add_dimensions(level, root, base_z)  if @options[:dimensions]
    end

    # --------------------------------------------------------------- dinding --
    def build_wall(wall, root, base_z)
      a = PlanGeometry.point(wall['a'])
      b = PlanGeometry.point(wall['b'])
      u = PlanGeometry.unit(a, b)
      n = PlanGeometry.left_normal(u)
      t = wall['thickness'].to_f.mm
      h = @spec.wall_height(wall['level']).mm
      openings = @spec.openings_of_wall(wall['id'])

      grp = wall_box(root.entities, a, b, n, t, base_z.mm, base_z.mm + h)
      if grp.nil?
        log << "Dinding #{wall['id']}: gagal membuat face."
        return
      end
      grp.name = "Wall_#{wall['id']}"
      grp.layer = @wall_layer
      tag_element(grp, 'wall', wall['id'], wall)
      grp.set_attribute(Dict::AUTOGEN, 'thickness_mm', wall['thickness'].to_f)
      grp.set_attribute(Dict::AUTOGEN, 'height_mm', @spec.wall_height(wall['level']))
      grp.set_attribute(Dict::AUTOGEN, 'length_mm', PlanGeometry.wall_length(wall).to_mm)
      apply_material(grp, 'cat_dinding')

      if openings.any?
        unless cut_openings(root.entities, grp, wall, openings, a, u, n, t, base_z)
          grp.erase!
          build_wall_segmented(root.entities, wall, openings, a, b, u, n, t, base_z)
          @stats[:walls_fallback] += 1
          log << "Dinding #{wall['id']}: boolean gagal -> mode segmentasi."
        end
      end
      @stats[:walls] += 1
    end

    # Balok dinding: face bawah + pushpull ke atas (selalu solid kalau geometri valid)
    def wall_box(entities, a, b, n, t, z0, z1)
      half = t / 2.0
      pts = [
        Geom::Point3d.new(a.x + n.x * half, a.y + n.y * half, z0),
        Geom::Point3d.new(b.x + n.x * half, b.y + n.y * half, z0),
        Geom::Point3d.new(b.x - n.x * half, b.y - n.y * half, z0),
        Geom::Point3d.new(a.x - n.x * half, a.y - n.y * half, z0)
      ]
      grp = entities.add_group
      face = grp.entities.add_face(pts)
      if face.nil?
        grp.erase!
        return nil
      end
      face.reverse! if face.normal.z < 0
      face.pushpull(z1 - z0)
      grp
    end

    # Potong bukaan dengan boolean solid (SketchUp 2019+)
    def cut_openings(entities, wall_grp, wall, openings, a, u, n, t, base_z)
      return false unless wall_grp.respond_to?(:subtract)
      return false if wall_grp.respond_to?(:manifold?) && !wall_grp.manifold?

      openings.each do |op|
        cutter = opening_cutter(entities, op, a, u, n, t, base_z)
        next if cutter.nil?
        begin
          wall_grp.subtract(cutter)
          @stats[:openings] += 1
        rescue StandardError => e
          log << "Potong #{op['id']} gagal: #{e.message}"
          cutter.erase! if cutter.valid?
          return false
        end
        cutter.erase! if cutter.valid?
      end
      true
    end

    def opening_cutter(entities, op, a, u, n, t, base_z)
      o0 = op['offset'].to_f.mm
      w  = op['width'].to_f.mm
      sill = op['sill'].to_f.mm
      h  = op['height'].to_f.mm
      ext = t / 2.0 + 200.mm         # tembus sisi dinding
      p1 = Geom::Point3d.new(a.x + u.x * o0, a.y + u.y * o0, base_z.mm + sill)
      p2 = Geom::Point3d.new(a.x + u.x * (o0 + w), a.y + u.y * (o0 + w), base_z.mm + sill)
      pts = [
        Geom::Point3d.new(p1.x + n.x * ext, p1.y + n.y * ext, p1.z),
        Geom::Point3d.new(p2.x + n.x * ext, p2.y + n.y * ext, p2.z),
        Geom::Point3d.new(p2.x - n.x * ext, p2.y - n.y * ext, p2.z),
        Geom::Point3d.new(p1.x - n.x * ext, p1.y - n.y * ext, p1.z)
      ]
      grp = entities.add_group
      face = grp.entities.add_face(pts)
      if face.nil?
        grp.erase!
        return nil
      end
      face.reverse! if face.normal.z < 0
      face.pushpull(h)
      grp
    end

    # Fallback tanpa boolean: pecah dinding menjadi potongan di sekitar bukaan.
    def build_wall_segmented(entities, wall, openings, a, b, u, n, t, base_z)
      total = PlanGeometry.wall_length(wall).to_mm
      h = @spec.wall_height(wall['level'])
      ops = openings.sort_by { |o| o['offset'].to_f }
      cursor = 0.0
      ops.each do |op|
        s = op['offset'].to_f
        e = s + op['width'].to_f
        add_segment(entities, wall, a, u, n, t, base_z, cursor, [s, cursor].max, 0, h)
        sill = op['sill'].to_f
        top = sill + op['height'].to_f
        add_segment(entities, wall, a, u, n, t, base_z, s, e, 0, sill) if sill > 1
        add_segment(entities, wall, a, u, n, t, base_z, s, e, top, h) if top < h - 1
        @stats[:openings] += 1
        cursor = e
      end
      add_segment(entities, wall, a, u, n, t, base_z, cursor, total, 0, h)
    end

    def add_segment(entities, wall, a, u, n, t, base_z, s, e, z0, z1)
      return if e - s < 1 || z1 - z0 < 1
      p1 = Geom::Point3d.new(a.x + u.x * s.mm, a.y + u.y * s.mm, 0)
      p2 = Geom::Point3d.new(a.x + u.x * e.mm, a.y + u.y * e.mm, 0)
      grp = wall_box(entities, p1, p2, n, t, base_z.mm + z0.mm, base_z.mm + z1.mm)
      return unless grp
      grp.name = "Wall_#{wall['id']}_part"
      grp.layer = @wall_layer
      tag_element(grp, 'wall', wall['id'], wall)
      apply_material(grp, 'cat_dinding')
    end


    # --------------------------------------------------- pintu & jendela -----
    # Bukaan tetap butuh ELEMEN (bukan cuma lubang) supaya bisa jadi IfcDoor /
    # IfcWindow dan masuk BOQ. Dibangun setelah dinding.
    def build_opening_elements(wall, root, base_z)
      a_mm = [wall['a'][0].to_f, wall['a'][1].to_f]
      u = PlanGeometry.unit(PlanGeometry.point(wall['a']), PlanGeometry.point(wall['b']))
      n = PlanGeometry.left_normal(u)
      t = wall['thickness'].to_f
      z0 = base_z

      @spec.openings_of_wall(wall['id']).each do |op|
        o0 = op['offset'].to_f
        w  = op['width'].to_f
        sill = op['sill'].to_f
        h  = op['height'].to_f
        top = sill + h
        f = [60.0, w / 4.0].min                     # tebal profil kusen

        grp = root.entities.add_group
        grp.name = "#{op['kind'] == 'door' ? 'Door' : 'Window'}_#{op['id']}"
        ents = grp.entities

        frame_mat = op['kind'] == 'door' ? 'kayu' : 'chrome'
        # kusen: dua tiang + ambang atas (+ ambang bawah untuk jendela)
        segment_box(ents, a_mm, u, n, o0, o0 + f, z0 + sill, z0 + top, t / 2.0 + 15, frame_mat)
        segment_box(ents, a_mm, u, n, o0 + w - f, o0 + w, z0 + sill, z0 + top, t / 2.0 + 15, frame_mat)
        segment_box(ents, a_mm, u, n, o0, o0 + w, z0 + top - f, z0 + top, t / 2.0 + 15, frame_mat)
        if op['kind'] == 'window'
          segment_box(ents, a_mm, u, n, o0, o0 + w, z0 + sill, z0 + sill + f, t / 2.0 + 15, frame_mat)
          # kaca
          segment_box(ents, a_mm, u, n, o0 + f, o0 + w - f, z0 + sill + f, z0 + top - f, 6, 'kaca')
        else
          # daun pintu (sedikit terbuka 12 derajat agar terbaca di 3D)
          leaf = root.entities.add_group
          leaf.name = "Leaf_#{op['id']}"
          segment_box(leaf.entities, a_mm, u, n, o0 + f, o0 + w - f, z0 + sill, z0 + top - f, 20, 'kayu')
          hinge = Geom::Point3d.new((a_mm[0] + u.x * (o0 + f)).mm,
                                    (a_mm[1] + u.y * (o0 + f)).mm, 0)
          leaf.transform!(Geom::Transformation.rotation(hinge, Geom::Vector3d.new(0, 0, 1),
                                                       12.degrees))
          leaf.transform!(Geom::Transformation.new(hinge))
          leaf.set_attribute(Dict::AUTOGEN, 'kind', 'door_leaf')
          leaf.set_attribute(Dict::AUTOGEN, 'element_id', "#{op['id']}-leaf")
          leaf.layer = @wall_layer
        end

        grp.layer = @wall_layer
        tag_element(grp, op['kind'] == 'door' ? 'door' : 'window', op['id'], op)
        grp.set_attribute(Dict::AUTOGEN, 'width_mm', w)
        grp.set_attribute(Dict::AUTOGEN, 'height_mm', h)
        grp.set_attribute(Dict::AUTOGEN, 'host_wall', wall['id'])
        @stats[:openings] += 0
      end
    end

    # Kotak di bidang dinding (semua argumen mm; s/e = jarak sepanjang centerline)
    def segment_box(entities, a_mm, u, n, s_mm, e_mm, z0_mm, z1_mm, half_mm, mat_key)
      return nil if (e_mm - s_mm).abs < 0.5 || (z1_mm - z0_mm).abs < 0.5
      corners = [[s_mm, half_mm], [e_mm, half_mm], [e_mm, -half_mm], [s_mm, -half_mm]]
      pts = corners.map do |sx, off|
        Geom::Point3d.new((a_mm[0] + u.x * sx + n.x * off).mm,
                          (a_mm[1] + u.y * sx + n.y * off).mm,
                          z0_mm.mm)
      end
      grp = entities.add_group
      face = grp.entities.add_face(pts)
      if face.nil?
        grp.erase!
        return nil
      end
      face.reverse! if face.normal.z < 0
      face.pushpull((z1_mm - z0_mm).mm)
      grp.material = ComponentLib.material(@model, mat_key)
      grp
    end

    # ------------------------------------------------------ lantai & plafon --
    def build_floors(level, root, base_z)
      @spec.rooms_of(level['id']).each do |room|
        poly = room['polygon']
        pts = poly.map { |p| Geom::Point3d.new(p[0].to_f.mm, p[1].to_f.mm, base_z.mm + 1.mm) }
        grp = face_group(root.entities, pts, "FLR_#{room['id']}")
        next if grp.nil?
        grp.layer = @wall_layer
        tag_element(grp, 'floor_finish', "FLR-#{room['id']}",
                    { 'room' => room['id'], 'finish' => room['floor_finish'],
                      'area_m2' => PlanGeometry.polygon_area_mm2(poly) / 1_000_000.0 })
        apply_material(grp, material_key_for_finish(room['floor_finish']))
        @stats[:floors] += 1
      end
    end

    def build_ceilings(level, root, base_z)
      @spec.rooms_of(level['id']).each do |room|
        poly = room['polygon']
        z = base_z.mm + @spec.ceiling_height(room).mm
        pts = poly.map { |p| Geom::Point3d.new(p[0].to_f.mm, p[1].to_f.mm, z) }
        grp = face_group(root.entities, pts, "CLG_#{room['id']}")
        next if grp.nil?
        grp.layer = @wall_layer
        tag_element(grp, 'ceiling_finish', "CLG-#{room['id']}",
                    { 'room' => room['id'],
                      'finish' => (room['ceiling'] || {})['finish'],
                      'height_mm' => @spec.ceiling_height(room),
                      'area_m2' => PlanGeometry.polygon_area_mm2(poly) / 1_000_000.0 })
        apply_material(grp, 'plafon')
        @stats[:ceilings] += 1
      end
    end

    # Face horizontal dari poligon, normal menghadap ke bawah (plafon) / atas (lantai)
    def face_group(entities, points, name)
      grp = entities.add_group
      face = grp.entities.add_face(points)
      if face.nil?
        grp.erase!
        return nil
      end
      grp.name = name
      grp
    end

    # ------------------------------------------------------------- furnitur --
    def build_furniture(level, root, base_z)
      @spec.room_list.each do |room|
        next unless room['level'] == level['id']
        @spec.furniture_of(room['id']).each do |fur|
          begin
            grp = ComponentLib.build_placed(@model, root.entities, fur, base_z)
          rescue StandardError => e
            log << "Furnitur #{fur['id']} gagal: #{e.message}"
            @stats[:skipped] += 1
            next
          end
          next if grp.nil?
          grp.layer = @fur_layer
          tag_element(grp, fur['type'] || 'furniture', fur['id'], fur)
          @stats[:furniture] += 1
        end
      end
    end

    # ---------------------------------------------------------------- tangga --
    # Tangga lurus parametrik per spec.stairs (ComponentLib.stair). Dipasang di
    # kontainer level asal; puncaknya menyandar ke elevasi level tujuan.
    def build_stairs(level, root, base_z)
      @spec.stairs_from(level['id']).each do |st|
        begin
          z_to = @spec.elevation(st['to_level'])
          geom = PlanGeometry.stair_geometry(st, base_z, z_to)
          grp = ComponentLib.stair(@model, root.entities, geom)
          if grp.nil?
            log << "Tangga #{st['id']}: gagal dibangun."
            next
          end
          grp.name = "Stair_#{st['id']}"
          grp.layer = @stair_layer
          tag_element(grp, 'stair', st['id'], st)
          grp.set_attribute(Dict::AUTOGEN, 'from_level', st['from_level'])
          grp.set_attribute(Dict::AUTOGEN, 'to_level', st['to_level'])
          grp.set_attribute(Dict::AUTOGEN, 'n_risers', geom['n_risers'])
          grp.set_attribute(Dict::AUTOGEN, 'riser_mm', geom['riser_mm'].round(1))
          grp.set_attribute(Dict::AUTOGEN, 'tread_mm', geom['tread_mm'])
          grp.set_attribute(Dict::AUTOGEN, 'width_mm', geom['width_mm'])
          @stats[:stairs] += 1
        rescue StandardError => e
          log << "Tangga #{st['id']} gagal: #{e.message}"
          @stats[:skipped] += 1
        end
      end
    end

    # ---------------------------------------------------------- skin finishing --
    # Lapisan finishing 12 mm di sisi dalam polygon tiap ruang, dipotong pada
    # bentang bukaan ruang itu, dipecah per pita finishing (wall_finish +
    # wall_finish_lower) — identik dengan scene3d._skin_pieces di Python.
    # Hanya bila opsi :wall_skins aktif (default mati, seperti jalur Python).
    def build_wall_skins(level, root, base_z)
      @spec.rooms_of(level['id']).each do |room|
        poly = room['polygon'] || []
        next if poly.length < 3

        ceil_h = @spec.ceiling_height(room)
        counters = Hash.new(0)
        skin_pieces(room, poly, ceil_h).each do |piece|
          grp = skin_box(root.entities, piece, base_z)
          next if grp.nil?

          fcode = piece['finish']
          counters[fcode] += 1
          grp.name = "Skin_#{room['id']}_#{fcode}"
          grp.layer = @wall_layer
          tag_element(grp, 'wall_skin', "SKN-#{room['id']}-#{fcode}-#{counters[fcode]}",
                      { 'room' => room['id'], 'level' => level['id'] })
          grp.set_attribute(Dict::AUTOGEN, 'finish', fcode)
          @stats[:wall_skins] += 1
        end
      end
    end

    # Satu potongan skin: face persegi dari 4 sudut (mm dunia) di-pushpull
    # setinggi pitanya; material dari kode finishing + nama finishingnya.
    def skin_box(entities, piece, base_z)
      z0 = base_z.to_f + piece['z0']
      pts = piece['corners'].map do |c|
        Geom::Point3d.new(c[0].to_f.mm, c[1].to_f.mm, z0.mm)
      end
      grp = entities.add_group
      face = grp.entities.add_face(pts)
      if face.nil?
        grp.erase!
        return nil
      end
      face.reverse! if face.normal.z < 0
      face.pushpull((piece['z1'] - piece['z0']).to_f.mm)
      finfo = @spec.finish(piece['finish'])
      grp.material = ComponentLib.material_for_finish(@model, piece['finish'],
                                                       finfo['name'].to_s)
      grp
    end

    # Potongan skin satu ruang: {corners [[x,y]...], z0, z1, finish}.
    # Tepi polygon ruang dicari sisi dalamnya (menuju centroid), bentang
    # bukaan ruang itu diproyeksikan dari garis dindingnya (offset+width)
    # dan memotong skin persis sepanjang bukaan.
    def skin_pieces(room, poly, ceil_h)
      h_wall = ceil_h.to_f
      return [] if h_wall <= 0 || poly.length < 3

      pts = poly.map { |pt| [pt[0].to_f, pt[1].to_f] }
      bands = []
      lower = room['wall_finish_lower'] || {}
      if lower['finish']
        hlow = [lower['height'].to_f, h_wall].min
        bands << [0.0, hlow, lower['finish']] if hlow > 0
        if h_wall - hlow > 1 && room['wall_finish']
          bands << [hlow, h_wall, room['wall_finish']]
        end
      elsif room['wall_finish']
        bands << [0.0, h_wall, room['wall_finish']]
      end
      return [] if bands.empty?

      cx, cy = PlanGeometry.polygon_centroid(pts)
      walls_by_id = {}
      @spec.wall_list.each { |w| walls_by_id[w['id']] = w }
      my_openings = @spec.openings_in_room(room['id'])

      out = []
      n = pts.length
      n.times do |i|
        p1 = pts[i]
        p2 = pts[(i + 1) % n]
        dx = p2[0] - p1[0]
        dy = p2[1] - p1[1]
        len = Math.sqrt(dx * dx + dy * dy)
        next if len < 50

        ux = dx / len
        uy = dy / len
        ninx = -uy
        niny = ux
        mx = (p1[0] + p2[0]) / 2.0
        my = (p1[1] + p2[1]) / 2.0
        if (cx - mx) * ninx + (cy - my) * niny < 0
          ninx = -ninx
          niny = -niny
        end

        cuts = []
        my_openings.each do |op|
          wall = walls_by_id[op['wall']]
          next if wall.nil? || wall['a'].nil? || wall['b'].nil?

          ax = wall['a'][0].to_f
          ay = wall['a'][1].to_f
          bx = wall['b'][0].to_f
          by = wall['b'][1].to_f
          wlen = Math.sqrt((bx - ax)**2 + (by - ay)**2)
          next if wlen < 1

          wux = (bx - ax) / wlen
          wuy = (by - ay) / wlen
          next if (wux * ux + wuy * uy).abs < 0.999

          s0 = op['offset'].to_f
          s1 = s0 + op['width'].to_f
          pax = ax + wux * s0
          pay = ay + wuy * s0
          pbx = ax + wux * s1
          pby = ay + wuy * s1
          perp = ((pax - p1[0]) * ninx + (pay - p1[1]) * niny).abs
          next if perp > 1000

          ta = (pax - p1[0]) * ux + (pay - p1[1]) * uy
          tb = (pbx - p1[0]) * ux + (pby - p1[1]) * uy
          lo = [0.0, [ta, tb].min].max
          hi = [len, [ta, tb].max].min
          next if hi - lo < 1

          sill = op['sill'].to_f
          cuts << [lo, hi, sill, sill + op['height'].to_f]
        end

        bps = ([0.0, len] + cuts.map { |c| c[0] } + cuts.map { |c| c[1] }).uniq.sort
        (bps.length - 1).times do |j|
          t0 = bps[j]
          t1 = bps[j + 1]
          next if t1 - t0 < 1

          tm = (t0 + t1) / 2.0
          zranges = [[0.0, h_wall]]
          cuts.each do |c0, c1, cz0, cz1|
            next unless tm >= c0 - 0.5 && tm <= c1 + 0.5

            nxt = []
            zranges.each do |rz0, rz1|
              nxt << [rz0, [cz0, rz1].min] if cz0 > rz0
              nxt << [[cz1, rz0].max, rz1] if cz1 < rz1
            end
            zranges = nxt.select { |a, b| b - a > 1 }
            break
          end

          corners = [
            [p1[0] + ux * t0 + ninx * 2, p1[1] + uy * t0 + niny * 2],
            [p1[0] + ux * t1 + ninx * 2, p1[1] + uy * t1 + niny * 2],
            [p1[0] + ux * t1 + ninx * 14, p1[1] + uy * t1 + niny * 14],
            [p1[0] + ux * t0 + ninx * 14, p1[1] + uy * t0 + niny * 14]
          ]
          zranges.each do |rz0, rz1|
            bands.each do |bz0, bz1, fcode|
              iz0 = [rz0, bz0].max
              iz1 = [rz1, bz1].min
              if iz1 - iz0 > 1
                out << { 'corners' => corners, 'z0' => iz0, 'z1' => iz1,
                         'finish' => fcode }
              end
            end
          end
        end
      end
      out
    end

    # ------------------------------------------------------------- dimensi ---
    def add_dimensions(level, root, base_z)
      ents = root.entities
      xs = @spec.walls_of(level['id']).map { |w| [w['a'][0].to_f, w['b'][0].to_f] }.flatten.uniq.sort
      ys = @spec.walls_of(level['id']).map { |w| [w['a'][1].to_f, w['b'][1].to_f] }.flatten.uniq.sort
      x0, x1 = xs.first, xs.last
      y0, y1 = ys.first, ys.last
      z = base_z.mm

      # total
      add_dim(ents, [x0, y0 - 900, z], [x1, y0 - 900, z], [0, -600.mm, 0])
      add_dim(ents, [x0 - 900, y0, z], [x0 - 900, y1, z], [-600.mm, 0, 0])
      add_dim(ents, [x0, y1 + 900, z], [x1, y1 + 900, z], [0, 600.mm, 0])
      add_dim(ents, [x1 + 900, y0, z], [x1 + 900, y1, z], [600.mm, 0, 0])

      # rantai antar as
      xs.each_cons(2) do |x_a, x_b|
        add_dim(ents, [x_a, y0 - 400, z], [x_b, y0 - 400, z], [0, -400.mm, 0])
      end
      ys.each_cons(2) do |y_a, y_b|
        add_dim(ents, [x0 - 400, y_a, z], [x0 - 400, y_b, z], [-400.mm, 0, 0])
      end
    end

    def add_dim(ents, p1, p2, offset)
      a = Geom::Point3d.new(p1[0].mm, p1[1].mm, p1[2])
      b = Geom::Point3d.new(p2[0].mm, p2[1].mm, p2[2])
      dim = ents.add_dimension_linear(a, b, offset)
      dim.layer = @dim_layer if dim
      @stats[:dimensions] += 1
      dim
    rescue StandardError => e
      log << "Dimensi gagal: #{e.message}"
      nil
    end

    # ------------------------------------------------------------ attribute --
    def tag_element(grp, kind, element_id, source)
      grp.set_attribute(Dict::AUTOGEN, 'kind', kind)
      grp.set_attribute(Dict::AUTOGEN, 'element_id', element_id)
      grp.set_attribute(Dict::AUTOGEN, 'level', source['level']) if source['level']
      grp.set_attribute(Dict::AUTOGEN, 'room', source['room']) if source['room']
      grp.set_attribute(Dict::AUTOGEN, 'boq_item', source['boq_item']) if source['boq_item']
      if source['dims']
        grp.set_attribute(Dict::AUTOGEN, 'dims_mm', source['dims'].join('x'))
      end
      grp.set_attribute(Dict::AUTOGEN, 'spec_version', @spec.project['spec_version'] || '1.0')
      grp
    end

    def apply_material(grp, key)
      grp.material = ComponentLib.material(@model, key)
    rescue StandardError
      nil
    end

    def material_key_for_finish(code)
      c = code.to_s.upcase
      return 'keramik_basah' if c.include?('3030')
      return 'keramik'       if c.include?('TL') || c.include?('KERAMIK')
      return 'kayu'          if c.include?('KAYU') || c.include?('WOOD')
      'keramik'
    end
  end
end
