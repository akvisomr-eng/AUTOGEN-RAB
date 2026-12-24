#-----------------------------------------------------------------------------
# ui.rb - panel HTML (HtmlDialog) berisi parameter pekerjaan interior.
#
# Panel ini adalah "form parameter" yang Anda minta: pilih file spec, atur opsi
# generate, lihat ringkasan & validasi, lalu jalankan seluruh pipeline tanpa
# menyentuh menu satu per satu.
#-----------------------------------------------------------------------------

require 'json'

module InteriorAutoGen
  class GeneratorDialog
    def initialize
      @dialog = UI::HtmlDialog.new(
        :dialog_title    => 'Interior AutoGen 0.1',
        :preferences_key => 'InteriorAutoGen.dialog',
        :scrollable      => true,
        :resizable       => true,
        :width           => 560,
        :height          => 800,
        :style           => UI::HtmlDialog::STYLE_DIALOG
      )
      @dialog.set_file(File.join(File.dirname(__FILE__), 'resources', 'ui.html'))
      attach_callbacks
    end

    def show
      @dialog.show
      push_state
    end

    def close
      @dialog.close
    end

    # ------------------------------------------------------------ callbacks --
    def attach_callbacks
      d = @dialog

      d.add_action_callback('ready') { |_ctx, _| push_state }

      d.add_action_callback('pick_spec') do |_ctx, _|
        path = Main.choose_spec
        next if path.nil?
        Main.remember_spec(path)
        push_state
      end

      d.add_action_callback('load_spec') do |_ctx, path|
        if path && !path.to_s.empty? && File.exist?(path.to_s)
          Main.remember_spec(path.to_s)
        end
        push_state
      end

      d.add_action_callback('validate') do |_ctx, _|
        spec = safe_spec
        next unless spec
        if spec.valid?
          log("Spec VALID.\n#{spec.summary}" + warnings_text(spec))
        else
          log("Spec TIDAK VALID:\n- " + spec.errors.first(15).join("\n- "))
        end
      end

      d.add_action_callback('run_build') do |_ctx, opts_json|
        spec = safe_spec
        next unless spec
        options = parse_options(opts_json)
        log("Memulai generate model... (opsi: #{options.inspect})")
        builder = Main.generate_model(spec.path, options.merge(silent: true))
        if builder
          log("Model selesai.\n#{builder.stats.inspect}")
        else
          log('Generate gagal - lihat pesan SketchUp.')
        end
        push_state
      end

      d.add_action_callback('run_ifc') do |_ctx, _|
        Main.tag_ifc
        log('Tag IFC selesai.')
        push_state
      end

      d.add_action_callback('run_scenes') do |_ctx, _|
        spec = safe_spec
        next unless spec
        pages = Scenes.build(Sketchup.active_model, spec)
        log("Scene dibuat: #{pages.compact.map(&:name).join(', ')}")
      end

      d.add_action_callback('run_takeoff') do |_ctx, _|
        Main.export_takeoff
        log('Takeoff selesai (CSV).')
      end

      d.add_action_callback('run_export') do |_ctx, _|
        Main.export_drawings
        log('Export gambar selesai.')
      end

      d.add_action_callback('run_pipeline') do |_ctx, opts_json|
        spec = safe_spec
        next unless spec
        options = parse_options(opts_json)
        log('Pipeline lengkap: generate -> IFC -> scene...')
        Main.pipeline(spec.path, options)
        push_state
      end

      d.add_action_callback('open_help') { |_ctx, _| Main.show_help }
    end

    # --------------------------------------------------------------- helper --
    def safe_spec
      path = Main.last_spec
      unless path && File.exist?(path)
        log("File spec belum ada: #{path}. Klik 'Pilih spec'.")
        return nil
      end
      SpecReader.new(path)
    rescue SpecError => e
      log("Gagal membaca spec: #{e.message}")
      nil
    end

    def parse_options(json_text)
      raw = json_text.is_a?(String) ? (JSON.parse(json_text) rescue {}) : (json_text || {})
      {
        furniture: raw.fetch('furniture', true),
        floors: raw.fetch('floors', true),
        ceilings: raw.fetch('ceilings', true),
        dimensions: raw.fetch('dimensions', true),
        stairs: raw.fetch('stairs', true),
        wall_skins: raw.fetch('wall_skins', false)
      }
    end

    def warnings_text(spec)
      return '' if spec.warnings.empty?
      "\nPeringatan:\n- " + spec.warnings.first(8).join("\n- ")
    end

    def log(text)
      @dialog.execute_script("AG.log(#{text.to_json})")
    rescue StandardError
      puts text
    end

    def push_state
      path = Main.last_spec
      state = {
        path: path.to_s,
        exists: File.exist?(path.to_s),
        summary: '',
        errors: [],
        warnings: [],
        stats: {}
      }
      if state[:exists]
        begin
          spec = SpecReader.new(path)
          state[:summary] = spec.summary
          state[:errors] = spec.errors.first(20)
          state[:warnings] = spec.warnings.first(20)
          state[:project] = spec.project
          state[:rooms] = spec.room_list.map do |r|
            { id: r['id'], name: r['name'], area: (PlanGeometry.polygon_area_mm2(r['polygon']) / 1e6).round(2) }
          end
        rescue SpecError => e
          state[:errors] = [e.message]
        end
      end
      @dialog.execute_script("AG.setState(#{state.to_json})")
    rescue StandardError => e
      puts "push_state gagal: #{e.message}"
    end
  end
end
