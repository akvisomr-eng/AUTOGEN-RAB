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
      @options = { dimensions: true, furniture: true, floors: true, ceilings: true }.merge(options)
      @log     = []
      @stats   = { walls: 0, walls_fallback: 0, openings: 0, floors: 0, ceilings: 0,
                  furniture: 0, dimensions: 0, skipped: 0 }
      @dim_layer = layer('AUTOGEN-DIMENSI')
      @fur_layer = layer('AUTOGEN-FURNITUR')
      @wall_layer = layer('AUTOGEN-DINDING')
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
      build_floors(level, root, base_z)    if @options[:floors]
      build_ceilings(level, root, base_z)  if @options[:ceilings]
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
            grp = ComponentLib.build(@model, root.entities, fur)
          rescue StandardError => e
            log << "Furnitur #{fur['id']} gagal: #{e.message}"
            @stats[:skipped] += 1
            next
          end
          place(grp, fur, base_z)
          grp.layer = @fur_layer
          tag_element(grp, fur['type'] || 'furniture', fur['id'], fur)
          @stats[:furniture] += 1
        end
      end
    end

    def place(grp, fur, base_z)
      pos = fur['position'] || [0, 0]
      elev = (fur['elevation'] || 0).to_f + base_z
      origin = Geom::Point3d.new(pos[0].to_f.mm, pos[1].to_f.mm, elev.mm)
      rot = Geom::Transformation.rotation(origin, Geom::Vector3d.new(0, 0, 1),
                                          fur['rotation'].to_f.degrees)
      move = Geom::Transformation.new(origin)
      grp.transform!(move * rot)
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
