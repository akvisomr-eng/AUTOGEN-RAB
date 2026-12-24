#-----------------------------------------------------------------------------
# main.rb - registrasi menu, alur kerja, dan jembatan ke UI.
#-----------------------------------------------------------------------------

require 'sketchup.rb'

dir = File.dirname(__FILE__)
%w[plan_geometry spec_reader component_lib builder ifc_tagger scenes takeoff exporter ui].each do |file|
  require File.join(dir, file)
end

module InteriorAutoGen
  module Main
    module_function

    DEF_LAST_SPEC = 'InteriorAutoGen/spec_path'.freeze

    def last_spec
      Sketchup.read_default(DEF_LAST_SPEC, nil) ||
        File.join(File.dirname(__FILE__), '..', '..', 'spec', 'example-project.json')
    end

    def remember_spec(path)
      Sketchup.write_default(DEF_LAST_SPEC, path)
    end

    # -------------------------------------------------------------- dialog ----
    def open_panel
      @dialog ||= GeneratorDialog.new
      @dialog.show
    end

    # ---------------------------------------------------------- operasi inti --
    def load_spec!(path = nil)
      path ||= choose_spec
      return nil if path.nil?
      spec = SpecReader.new(path)
      remember_spec(path)
      spec
    end

    def choose_spec
      start = File.dirname(last_spec.to_s)
      path = UI.openpanel('Pilih project.spec.json', start, 'JSON|*.json||')
      path
    end

    def generate_model(path = nil, options = {})
      spec = load_spec!(path)
      return unless spec

      unless spec.valid?
        UI.messagebox("Spec belum valid:\n\n" + spec.errors.first(12).join("\n"))
        return
      end

      model = Sketchup.active_model
      model.start_operation('AutoGen: hapus model lama', true)
      remove_previous(model)
      model.commit_operation

      builder = Builder.new(model, spec, options).run
      stats = builder.stats
      msg = "Model selesai dibangun.\n\n" \
            "Dinding     : #{stats[:walls]} (fallback: #{stats[:walls_fallback]})\n" \
            "Bukaan      : #{stats[:openings]}\n" \
            "Lantai      : #{stats[:floors]}\n" \
            "Plafon      : #{stats[:ceilings]}\n" \
            "Furnitur    : #{stats[:furniture]}\n" \
            "Tangga      : #{stats[:stairs].to_i}\n" \
            "Skin        : #{stats[:wall_skins].to_i}\n" \
            "Dimensi     : #{stats[:dimensions]}\n"
      msg += "\nLog:\n" + builder.log.first(8).join("\n") unless builder.log.empty?
      puts msg
      sketchup_ui_message(msg) unless options[:silent]
      builder
    rescue SpecError => e
      UI.messagebox("Spec error:\n#{e.message}")
      nil
    rescue StandardError => e
      UI.messagebox("Gagal generate model:\n#{e.message}\n\n#{e.backtrace.first(3).join("\n")}")
      nil
    end

    def remove_previous(model)
      model.entities.to_a.each do |e|
        next unless e.is_a?(Sketchup::Group)
        d = e.attribute_dictionary(Dict::AUTOGEN)
        e.erase! if d && d['kind'] == 'level_container'
      end
    end

    def tag_ifc
      model = Sketchup.active_model
      spec_path = last_spec
      project_id = 'PRJ'
      if spec_path && File.exist?(spec_path)
        begin
          project_id = JSON.parse(File.read(spec_path)).dig('meta', 'id') || 'PRJ'
        rescue StandardError
          project_id = 'PRJ'
        end
      end
      model.start_operation('AutoGen: tag IFC', true)
      count = IfcTagger.tag(model.entities, project_id: project_id)
      model.commit_operation
      tally = IfcTagger.summarize(model)
      lines = tally.map { |k, v| "  #{k}: #{v}" }.sort.join("\n")
      UI.messagebox("Selesai menandai #{count} elemen.\n\n#{lines}\n\n" \
                    "Berikutnya: File > Export > 3D Model > IFC.")
    end

    def create_scenes
      spec = load_spec!
      return unless spec
      pages = Scenes.build(Sketchup.active_model, spec)
      UI.messagebox("#{pages.compact.length} scene dibuat:\n" +
                    pages.compact.map { |p| "  - #{p.name}" }.join("\n"))
    end

    def export_takeoff
      model = Sketchup.active_model
      path = UI.savepanel('Simpan takeoff CSV', Dir.home, 'takeoff-model.csv')
      return unless path
      info = Takeoff.export_csv(model, path)
      msg = "Takeoff model -> #{info[:path]}\n#{info[:rows]} elemen."
      spec_path = last_spec
      if spec_path && File.exist?(spec_path)
        begin
          spec = SpecReader.new(spec_path)
          cmp = Takeoff.compare(model, spec)
          msg += "\n\nPerbandingan model vs spec:\n" \
                 "  luas dinding: model #{cmp[:walls][:model]} m2 / spec #{cmp[:walls][:spec]} m2\n" \
                 "  luas lantai : model #{cmp[:floors][:model]} m2 / spec #{cmp[:floors][:spec]} m2"
        rescue StandardError => e
          msg += "\n(bandingkan gagal: #{e.message})"
        end
      end
      UI.messagebox(msg)
    end

    def export_drawings
      model = Sketchup.active_model
      dir = UI.select_directory(title: 'Pilih folder export gambar') if UI.respond_to?(:select_directory)
      dir ||= File.dirname(last_spec.to_s)
      results = Exporter.export_all_scenes(model, dir, 'pdf')
      ok = results.count { |r| r[:ok] }
      msg = "Export scene -> PDF: #{ok}/#{results.length} berhasil di #{dir}\n\n" +
            results.reject { |r| r[:ok] }.first(3)
                   .map { |r| "  gagal: #{File.basename(r[:path])} - #{r[:message]}" }.join("\n")
      msg += "\n\nUntuk DWG/DXF 2D gunakan File > Export > 2D Model pada scene denah."
      UI.messagebox(msg)
    end

    def pipeline(spec_path = nil, options = {})
      builder = generate_model(spec_path, options)
      return unless builder
      model = Sketchup.active_model
      spec = builder.instance_variable_get(:@spec)
      model.start_operation('AutoGen: tag IFC', true)
      IfcTagger.tag(model.entities, project_id: spec.project['id'])
      model.commit_operation
      Scenes.build(model, spec)
      model.active_view.zoom_extents
      UI.messagebox('Pipeline selesai: model + tag IFC + scene standar.')
    end

    def show_help
      UI.messagebox(<<~TEXT)
        INTERIOR AUTOGEN - STRUKTUR SPEC

        Semua parameter ada di satu file JSON (lihat spec/example-project.json):

          meta            identitas proyek + rate_file
          conventions     tinggi dinding, konvensi offset bukaan
          cost_policy     overhead, kontingensi, PPN
          finishes        katalog finishing -> kode pekerjaan BOQ
          levels          daftar lantai
          walls           id, a[x,y], b[x,y], thickness, height
          openings        wall, offset (dari titik A), width, height, sill
          rooms           polygon, floor/wall/skirting finish, ceiling
          furniture       type, dims[mm], position[x,y], rotation, boq_item
          project_extras  pekerjaan level proyek (proteksi, dll)

        Alur: edit spec -> Generate Model -> Tag IFC -> Scene -> Export.
      TEXT
    end

    def sketchup_ui_message(text)
      if defined?(UI) && UI.respond_to?(:messagebox)
        UI.messagebox(text)
      else
        puts text
      end
    end
  end

  # --------------------------------------------------------------- menu -----
  unless file_loaded?(__FILE__)
    menu = UI.menu('Extensions')
    sub = menu.add_submenu('Interior AutoGen')
    sub.add_item('Panel Generator...')            { Main.open_panel }
    sub.add_separator
    sub.add_item('1. Generate Model dari Spec...') { Main.generate_model }
    sub.add_item('2. Tag IFC pada Model')          { Main.tag_ifc }
    sub.add_item('3. Buat Scene Standar')          { Main.create_scenes }
    sub.add_item('4. Export Takeoff (CSV)')        { Main.export_takeoff }
    sub.add_item('5. Export Gambar 2D & IFC')      { Main.export_drawings }
    sub.add_separator
    sub.add_item('Jalankan semua (Generate + IFC + Scene)') { Main.pipeline }
    sub.add_item('Bantuan: struktur spec')         { Main.show_help }
    file_loaded(__FILE__)
  end
end
