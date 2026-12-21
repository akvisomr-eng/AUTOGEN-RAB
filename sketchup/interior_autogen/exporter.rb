#-----------------------------------------------------------------------------
# exporter.rb - export gambar 2D (DXF/DWG/PDF/PNG) dan IFC dari scene.
#
# CATATAN PENTING:
#   * LayOut tidak punya API scripting di SketchUp 2022, jadi "gambar kerja
#     otomatis" dijalankan dengan: scene rapi -> export 2D (DWG/DXF/PDF).
#     Untuk sheet dengan kop & tata letak bebas, jalankan generator DXF Python
#     (python/autogen/dxf_out.py) yang menggambar langsung dari spec.
#   * Export IFC ada di SketchUp Pro 2020+ (File > Export > 3D Model > IFC).
#     Kunci opsi di API berbeda antar versi, karena itu semua panggilan di sini
#     dibungkus rescue dan memberi instruksi manual kalau gagal.
#-----------------------------------------------------------------------------

module InteriorAutoGen
  module Exporter
    module_function

    def export_2d(model, scene_name, path)
      options = {
        :page               => scene_name,
        :acad_version       => 'R2000',
        :preview            => false,
        :always_show_edges  => false,
        :all_pages          => false
      }
      begin
        ok = model.export(path, options)
        return { ok: ok, path: path, message: ok ? 'berhasil' : 'export mengembalikan false' }
      rescue StandardError => e
        return { ok: false, path: path,
                 message: "#{e.message} - buka scene #{scene_name} lalu File > Export > 2D Model (DWG/DXF)." }
      end
    end

    def export_ifc(model, path)
      begin
        ok = model.export(path, { :ifc_version => 'IFC 2x3' })
        return { ok: ok, path: path, message: ok ? 'berhasil' : 'export mengembalikan false' }
      rescue StandardError => e
        return { ok: false, path: path,
                 message: "#{e.message} - gunakan File > Export > 3D Model > IFC " \
                          '(pastikan kelas IFC sudah ditanam lewat menu "Tag IFC").' }
      end
    end

    def export_png(model, path, width = 2000, height = 1400)
      begin
        model.active_view.write_image({ :filename => path, :width => width,
                                        :height => height, :antialias => true })
        { ok: true, path: path, message: 'berhasil' }
      rescue StandardError => e
        { ok: false, path: path, message: e.message }
      end
    end

    # Export semua scene menjadi PDF (1 file per scene)
    def export_all_scenes(model, dir, format = 'pdf')
      results = []
      model.pages.each do |page|
        safe = page.name.gsub(/[^0-9A-Za-z_\-]/, '_')
        path = File.join(dir, "#{safe}.#{format}")
        model.active_view.camera = page.camera if page.respond_to?(:camera)
        begin
          model.export(path, { :page => page.name })
          results << { ok: true, path: path, message: 'berhasil' }
        rescue StandardError => e
          results << { ok: false, path: path, message: e.message }
        end
      end
      results
    end
  end
end
