#-----------------------------------------------------------------------------
# scenes.rb - membuat scene standar (denah, plafon, tampak, potongan, iso).
#
# Ini pengganti otomatisasi LayOut yang tidak tersedia di SketchUp 2022:
# dengan scene yang rapi, export DWG/PDF 2D menjadi satu klik, dan LayOut
# tinggal memilih scene tersebut secara manual.
#-----------------------------------------------------------------------------

module InteriorAutoGen
  module Scenes
    module_function

    def build(model, spec, opts = {})
      bbox = drawing_bounds(model, spec)
      return [] if bbox.nil?

      (cx, cy) = [bbox[0] + bbox[2] / 2.0, bbox[1] + bbox[3] / 2.0]
      size_x, size_y = bbox[2], bbox[3]
      span = [size_x, size_y].max
      created = []

      # 1. denah (ortogonal, dari atas)
      cam = ortho_top(cx, cy, span * 1.25)
      model.active_view.camera = cam
      created << add_page(model, '01-Denah')

      # 2. plafon (furnitur disembunyikan)
      fur_layer = model.layers['AUTOGEN-FURNITUR']
      page = add_page(model, '02-Plafon')
      page.set_visibility(fur_layer, false) if page && fur_layer
      created << page

      # 3. tampak depan / belakang / samping (ortogonal)
      %w[Depan Belakang Samping-Kiri Samping-Kanan].each_with_index do |name, i|
        angle = [0, 180, 90, 270][i]
        vec = Geom::Vector3d.new(Math.cos(angle.degrees), Math.sin(angle.degrees), 0)
        eye = Geom::Point3d.new(cx.mm + vec.x * (span * 1.5).mm,
                                cy.mm + vec.y * (span * 1.5).mm,
                                (span * 0.35).mm)
        target = Geom::Point3d.new(cx.mm, cy.mm, (span * 0.18).mm)
        cam = Sketchup::Camera.new(eye, target, Geom::Vector3d.new(0, 0, 1))
        cam.perspective = false
        cam.height = span.mm * 1.1
        model.active_view.camera = cam
        created << add_page(model, "03-Tampak-#{name}")
      end

      # 4. perspektif iso (untuk presentasi)
      eye = Geom::Point3d.new((cx + span * 1.1).mm, (cy - span * 1.1).mm, (span * 0.95).mm)
      target = Geom::Point3d.new(cx.mm, cy.mm, 0)
      cam = Sketchup::Camera.new(eye, target, Geom::Vector3d.new(0, 0, 1))
      cam.perspective = true
      cam.fov = 55.0
      model.active_view.camera = cam
      created << add_page(model, '04-Perspektif')

      model.active_view.invalidate
      created.compact
    end

    def ortho_top(cx, cy, span)
      eye = Geom::Point3d.new(cx.mm, cy.mm, (span * 2.0).mm)
      target = Geom::Point3d.new(cx.mm, cy.mm, 0)
      cam = Sketchup::Camera.new(eye, target, Geom::Vector3d.new(0, 1, 0))
      cam.perspective = false
      cam.height = span.mm
      cam
    rescue StandardError
      Sketchup::Camera.new(eye, target, Geom::Vector3d.new(0, 1, 0))
    end

    def add_page(model, name)
      existing = model.pages[name]
      return existing if existing
      model.pages.add(name)
    rescue StandardError => e
      puts "AutoGen scene gagal (#{name}): #{e.message}"
      nil
    end

    # [cx, cy, ukuran_x, ukuran_y] dari spec (mm) - tidak tergantung isi model
    def drawing_bounds(model, spec)
      xs = []
      ys = []
      spec.wall_list.each do |w|
        xs << w['a'][0].to_f << w['b'][0].to_f
        ys << w['a'][1].to_f << w['b'][1].to_f
      end
      return nil if xs.empty?
      [ (xs.min + xs.max) / 2.0, (ys.min + ys.max) / 2.0,
        xs.max - xs.min, ys.max - ys.min ]
    end
  end
end
