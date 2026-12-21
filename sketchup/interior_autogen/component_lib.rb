#-----------------------------------------------------------------------------
# component_lib.rb - pustaka komponen parametrik.
#
# Prinsip: setiap furnitur dibangun dari kotak (dan beberapa silinder) sesuai
# `dims` di spec. Tidak butuh file .skp eksternal, jadi ekstensi tetap ringan
# dan mudah dipindah. Kalau nanti Anda punya library .skp sendiri, cukup ganti
# isi `build()` dengan `model.definitions.load(path)` + `entities.add_instance`.
#-----------------------------------------------------------------------------

module InteriorAutoGen
  module ComponentLib
    PALETTE = {
      'cat_dinding'  => [238, 233, 226],
      'plafon'       => [250, 250, 248],
      'keramik'      => [217, 210, 197],
      'keramik_basah'=> [200, 202, 200],
      'kayu'         => [185, 141, 95],
      'hpl_putih'    => [242, 240, 236],
      'hpl_grey'     => [154, 160, 166],
      'hpl_walnut'   => [110, 79, 55],
      'granit'       => [62, 62, 62],
      'kain'         => [185, 191, 199],
      'sanitair'     => [251, 251, 251],
      'chrome'       => [201, 205, 209],
      'kaca'         => [190, 214, 226]
    }.freeze

    module_function

    # ------------------------------------------------------------ material --
    def material(model, key)
      rgb = PALETTE[key] || [200, 200, 200]
      name = "AG-#{key}"
      mat = model.materials[name]
      unless mat
        mat = model.materials.add(name)
        mat.color = Sketchup::Color.new(rgb[0], rgb[1], rgb[2])
        if key == 'kaca'
          mat.alpha = 0.35
          mat.set_attribute('AutoGen', 'translucent', true)
        end
      end
      mat
    end

    def material_for_finish(model, finish_code, default_key = 'cat_dinding')
      key = case finish_code.to_s.upcase
            when /TILE|KERAMIK|TL-/ then 'keramik'
            when /GYP|PLAFON/ then 'plafon'
            when /WOOD|KAYU|WALNUT/ then 'kayu'
            else default_key
            end
      material(model, key)
    end

    # ---------------------------------------------------------------- box ---
    # origin = pojok kiri-bawah-depan (Array mm), size = [w, d, h] mm
    def box(entities, origin, size, mat = nil)
      w = size[0].to_f.mm
      d = size[1].to_f.mm
      h = size[2].to_f.mm
      return nil if w <= 0 || d <= 0 || h <= 0

      x, y, z = origin[0].to_f.mm, origin[1].to_f.mm, origin[2].to_f.mm
      pts = [
        Geom::Point3d.new(x,     y,     z),
        Geom::Point3d.new(x + w, y,     z),
        Geom::Point3d.new(x + w, y + d, z),
        Geom::Point3d.new(x,     y + d, z)
      ]
      grp = entities.add_group
      face = grp.entities.add_face(pts)
      return nil unless face
      face.reverse! if face.normal.z < 0
      face.pushpull(h)
      grp.material = mat if mat
      grp
    end

    def cylinder(entities, center, radius, height, mat = nil)
      x, y, z = center[0].to_f.mm, center[1].to_f.mm, center[2].to_f.mm
      grp = entities.add_group
      edges = grp.entities.add_circle(Geom::Point3d.new(x, y, z),
                                      Geom::Vector3d.new(0, 0, 1),
                                      radius.to_f.mm, 16)
      face = grp.entities.add_face(edges)
      return nil unless face
      face.reverse! if face.normal.z < 0
      face.pushpull(height.to_f.mm)
      grp.material = mat if mat
      grp
    end

    # --------------------------------------------------------------- builder --
    # Membuat satu item furnitur (group) di dalam `entities`.
    # Koordinat lokal: berpusat di (0,0), z = 0 di lantai.
    def build(model, entities, fur)
      dims = (fur['dims'] || [600, 600, 800]).map(&:to_f)
      w, d, h = dims[0], dims[1], dims[2]
      type = (fur['type'] || 'generic').to_s
      hpl  = material(model, material_key_for(fur))
      white = material(model, 'hpl_putih')
      grey  = material(model, 'hpl_grey')

      grp = entities.add_group
      ge  = grp.entities

      case type
      when 'wardrobe', 'wall_cabinet'
        body(ge, w, d, h, hpl, white)
      when 'kitchen_base'
        kitchen_base(ge, w, d, h, hpl, grey, model)
      when 'tv_cabinet'
        tv_cabinet(ge, w, d, h, hpl)
      when 'bed'
        bed(ge, w, d, h, hpl, model)
      when 'sofa'
        sofa(ge, w, d, h, model)
      when 'desk'
        desk(ge, w, d, h, hpl)
      when 'dining_set'
        dining_set(ge, w, d, h, hpl, model)
      when 'vanity'
        vanity(ge, w, d, h, model)
      when 'closet'
        closet(ge, w, d, h, model)
      when 'shower'
        shower(ge, w, d, h, model)
      else
        body(ge, w, d, h, hpl, white)
      end

      grp.name = fur['name'] || fur['id']
      grp
    end

    def material_key_for(fur)
      finish = (fur['finish'] || '').to_s.downcase
      return 'hpl_walnut' if finish.include?('walnut')
      return 'hpl_grey'   if finish.include?('grey') || finish.include?('abu')
      return 'kayu'       if finish.include?('wood') || finish.include?('kayu')
      return 'granit'     if finish.include?('granit')
      'hpl_putih'
    end

    # Kabinet umum: badan + pintu + plinth
    def body(ge, w, d, h, mat, accent)
      box(ge, [-w / 2, -d / 2, 80], [w, d, h - 80], mat)          # badan kabinet
      box(ge, [-w / 2, -d / 2, 0], [w, d, 80], accent)             # plinth
      doors = [(w / 600.0).round, 1].max
      doors.times do |i|
        dw = w / doors
        x = -w / 2 + i * dw
        box(ge, [x + 6, d / 2 - 18, 90], [dw - 12, 18, h - 100], accent)  # daun pintu
      end
    end

    def kitchen_base(ge, w, d, h, mat, accent, model)
      box(ge, [-w / 2, -d / 2, 0], [w, d - 30, h - 40], mat)          # badan
      box(ge, [-w / 2, -d / 2, 0], [w, 60, 100], accent)              # plinth (mundur)
      box(ge, [-w / 2, -d / 2, h - 40], [w, d, 40],
          material(model, 'granit'))                                  # countertop
      doors = [(w / 600.0).round, 1].max
      doors.times do |i|
        dw = w / doors
        x = -w / 2 + i * dw
        box(ge, [x + 6, d / 2 - 30, 110], [dw - 12, 18, h - 160], accent)
      end
    end

    def tv_cabinet(ge, w, d, h, mat)
      box(ge, [-w / 2, -d / 2, 0], [w, d, h * 0.55], mat)             # kabinet bawah
      box(ge, [-w / 2, -d / 2, h * 0.55], [w, d * 0.4, h * 0.45], mat) # rak atas (mundur)
      box(ge, [-w * 0.3, -d / 2 - 40, h * 0.75], [w * 0.6, 60, h * 0.9], nil) # bidang TV
    end

    def bed(ge, w, d, h, mat, model)
      headboard = 120
      box(ge, [-w / 2, -d / 2, 0], [w, d, 250], mat)                       # dipan
      box(ge, [-w / 2 + 40, -d / 2 + 40, 250],
          [w - 80, d - 80 - headboard, h - 250],
          material(model, 'kain'))                                         # kasur
      box(ge, [-w / 2, -d / 2, 0], [w, headboard, h + 500], mat)           # headboard
    end

    def sofa(ge, w, d, h, model)
      fab = material(model, 'kain')
      box(ge, [-w / 2, -d / 2, 0], [w, d, 380], fab)                       # dudukan
      box(ge, [-w / 2, -d / 2, 380], [w, 200, h - 380], fab)               # sandaran
      box(ge, [-w / 2, -d / 2, 380], [140, d, 260], fab)                   # sandaran tangan
      box(ge, [w / 2 - 140, -d / 2, 380], [140, d, 260], fab)
    end

    def desk(ge, w, d, h, mat)
      box(ge, [-w / 2, -d / 2, h - 40], [w, d, 40], mat)                   # top
      box(ge, [-w / 2, -d / 2, 0], [40, d, h - 40], mat)                   # kaki kiri
      box(ge, [w / 2 - 40, -d / 2, 0], [40, d, h - 40], mat)               # kaki kanan
    end

    def dining_set(ge, w, d, h, mat, model)
      box(ge, [-w / 2, -d / 2, h - 40], [w, d, 40], mat)
      [[-1, -1], [1, -1], [1, 1], [-1, 1]].each do |sx, sy|
        box(ge, [sx * (w / 2 - 80) - 30, sy * (d / 2 - 80) - 30, 0], [60, 60, h - 40], mat)
      end
      chair = material(model, 'kain')
      [[-0.1, -1.0], [0.45, -1.0], [-0.1, 1.0], [0.45, 1.0]].each do |px, py|
        cx = px * w
        cy = py * (d / 2 + 220)
        box(ge, [cx - 200, cy - 200, 420], [400, 400, 60], chair)
        box(ge, [cx - 200, cy - 200, 0], [400, 400, 420], mat)
      end
    end

    def vanity(ge, w, d, h, model)
      box(ge, [-w / 2, -d / 2, 300], [w, d, h - 300], material(model, 'hpl_putih'))
      box(ge, [-w / 2, -d / 2, h], [w, d, 40], material(model, 'granit'))
      cylinder(ge, [0, 0, h], 180, 140, material(model, 'sanitair'))
      box(ge, [-w / 2, -d / 2 + 40, h + 300], [w, 30, 700], material(model, 'kaca'))
    end

    def closet(ge, w, d, h, model)
      box(ge, [-w / 2, -d / 2, 0], [w, d, h * 0.55], material(model, 'sanitair'))
      box(ge, [-w / 2, -d / 2, h * 0.55], [w, d * 0.35, h * 0.9],
          material(model, 'sanitair'))
      cylinder(ge, [0, d * 0.12, h * 0.55], w * 0.42, 60, material(model, 'sanitair'))
    end

    def shower(ge, w, d, h, model)
      chrome = material(model, 'chrome')
      box(ge, [-w / 2, -d / 2, 0], [w, d, 60], material(model, 'sanitair'))  # tray
      cylinder(ge, [0, -d / 2 + 60, 60], 25, h - 60, chrome)                 # pipa
      cylinder(ge, [0, -d / 2 + 60, h - 40], 120, 30, chrome)                # kepala shower
    end
  end
end
