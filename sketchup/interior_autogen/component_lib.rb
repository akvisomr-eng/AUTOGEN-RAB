#-----------------------------------------------------------------------------
# component_lib.rb - pustaka komponen parametrik.
#
# Prinsip: setiap furnitur dibangun dari kotak (dan beberapa silinder) sesuai
# `dims` di spec, jadi ekstensi tetap ringan dan mudah dipindah.
#
# Library komponen .skp (roadmap Fase 1.3): kalau ada berkas .skp pada folder
# `components/` di samping ekstensi, furnitur TIDAK dibangun parametrik —
# definisinya dimuat sekali (`model.definitions.load`) lalu ditempatkan sebagai
# instance (`entities.add_instance`) pada posisi & rotasi yang sama seperti
# versi parametrik. Pemetaannya di `components/components.json`:
# tipe furnitur (atau nama `component` eksplisit di spec) -> berkas .skp.
# Berkas yang tidak ada -> fallback parametrik (perilaku lama tetap utuh).
# Konvensi origin komponen .skp: tengah alas di lantai (x, y di tengah
# footprint, z = 0 di lantai) — sama seperti builder parametrik di bawah.
#
# Tangga (Fase 1.1) juga dibangun di sini dari `PlanGeometry.stair_geometry`.
#-----------------------------------------------------------------------------

require 'json'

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
      'kaca'         => [190, 214, 226],
      'beton'        => [178, 178, 170]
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

    def material_for_finish(model, finish_code, finish_name = '', default_key = 'cat_dinding')
      s = "#{finish_code} #{finish_name}".upcase
      key = case s
            when /TIL|TILE|KERAMIK|TL-/ then 'keramik'
            when /PNL|WPC|PANEL/ then 'kayu'
            when /GYP|PLAFON/ then 'plafon'
            when /WOOD|KAYU|WALNUT/ then 'kayu'
            when /CAT/ then 'cat_dinding'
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

    # ------------------------------------------------------- library .skp --
    # Folder library komponen: default `<folder ekstensi>/components`.
    # Bisa diganti (mis. oleh tes) lewat `ComponentLib.library_path=`.
    class << self
      # Mengganti folder library juga membuang cache manifest.
      def library_path=(path)
        @library_path = path
        @library_manifest = nil
      end
    end

    def library_path
      @library_path ||= File.join(File.dirname(File.expand_path(__FILE__)), '..', 'components')
    end

    # components.json -> {'components' => {tipe => berkas | {'file'=>, 'name'=>}}}
    def library_manifest
      @library_manifest ||= begin
        path = File.join(library_path, 'components.json')
        if File.exist?(path)
          parsed = JSON.parse(File.read(path)) rescue nil
          parsed.is_a?(Hash) ? parsed : {}
        else
          {}
        end
      end
    end

    # Definisi komponen eksternal untuk satu furnitur, atau nil bila tidak ada
    # berkasnya (pemanggil lalu memakai builder parametrik). Nama komponen
    # eksplisit di spec (`fur['component']`) didahulukan atas tipe furnitur.
    def external_component(model, fur)
      type = fur['type'].to_s
      cname = fur['component'].to_s
      comps = library_manifest['components'] || {}
      entry = nil
      entry = comps[cname] if !cname.empty? && comps.key?(cname)
      entry ||= comps[type]
      return nil if entry.nil?

      file = entry.is_a?(Hash) ? entry['file'] : entry
      dname = entry.is_a?(Hash) ? entry['name'] : nil
      return nil if file.nil? || file.to_s.empty?
      if dname
        existing = (model.definitions[dname] rescue nil)
        return existing if existing
      end

      path = File.join(library_path, file.to_s)
      File.exist?(path) ? model.definitions.load(path) : nil
    end

    # Transformasi penempatan: geser ke `origin_mm` lalu rotasi di titik itu
    # (urutan `move * rot` yang sama dengan Builder#place versi lama).
    def placement_transform(origin_mm, rotation_deg)
      origin = Geom::Point3d.new(origin_mm[0].to_f.mm, origin_mm[1].to_f.mm,
                                 origin_mm[2].to_f.mm)
      rot = Geom::Transformation.rotation(origin, Geom::Vector3d.new(0, 0, 1),
                                          rotation_deg.to_f.degrees)
      Geom::Transformation.new(origin) * rot
    end

    # Bangun + tempatkan satu furnitur: .skp dari library bila ada
    # (instance, definisi dimuat sekali), selain itu parametrik seperti semula.
    def build_placed(model, entities, fur, base_z)
      pos = fur['position'] || [0, 0]
      elev = (fur['elevation'] || 0).to_f + base_z.to_f
      origin_mm = [pos[0].to_f, pos[1].to_f, elev]
      ext = external_component(model, fur)
      if ext
        inst = entities.add_instance(ext, placement_transform(origin_mm, fur['rotation']))
        if inst && inst.respond_to?(:name=) && (fur['name'] || fur['id'])
          inst.name = fur['name'] || fur['id']
        end
        inst
      else
        grp = build(model, entities, fur)
        grp.transform!(placement_transform(origin_mm, fur['rotation'])) if grp
        grp
      end
    end

    # ------------------------------------------------------------------ stair --
    # Tangga lurus parametrik -> grup berisi kotak anak tangga solid.
    # `geom` dari PlanGeometry.stair_geometry (Python: stairs.compute_stair).
    # Lokal: x = arah naik, y = lebar (tengah di 0), z = 0 di lantai asal;
    # lalu grup diputar bearing & digeser ke titik start dunia.
    def stair(model, entities, geom)
      mat = material(model, 'beton')
      grp = entities.add_group
      ge = grp.entities
      riser = geom['riser_mm'].to_f
      tread = geom['tread_mm'].to_f
      width = geom['width_mm'].to_f
      geom['steps'].each do |st|
        i = st['index'].to_i - 1
        ztop = riser * (i + 1)
        box(ge, [i * tread, -width / 2.0, 0], [tread, width, ztop], mat)
      end
      grp.transform!(placement_transform(
                       [geom['start'][0], geom['start'][1], geom['z_from_mm']],
                       geom['bearing_deg']))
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
