#-----------------------------------------------------------------------------
# spec_reader.rb - membaca project.spec.json + kartu harga, memvalidasi, dan
# menyediakan akses yang aman ke Builder.
#
# Spec adalah SATU-SATUNYA sumber data. Ekstensi ini tidak menyimpan parameter
# di dalam model: kalau spec berubah, model di-generate ulang (bukan diedit
# manual), sehingga model & BOQ tidak pernah "melenceng" satu sama lain.
#-----------------------------------------------------------------------------

require 'json'

module InteriorAutoGen
  class SpecError < StandardError; end

  class SpecReader
    attr_reader :data, :path, :walls, :rooms, :levels, :openings, :furniture,
                :stairs, :finishes, :warnings, :errors

    def initialize(path)
      @path = path
      unless File.exist?(path)
        raise SpecError, "File spec tidak ditemukan: #{path}"
      end
      begin
        @data = JSON.parse(File.read(path))
      rescue JSON::ParserError => e
        raise SpecError, "JSON tidak valid: #{e.message}"
      end

      @walls     = {}
      @rooms     = {}
      @levels    = {}
      @openings  = @data['openings'] || []
      @furniture = @data['furniture'] || []
      @stairs    = @data['stairs'] || []
      @finishes  = @data['finishes'] || {}
      @warnings  = []
      @errors    = []

      (@data['walls'] || []).each  { |w| @walls[w['id']]  = w }
      (@data['rooms'] || []).each  { |r| @rooms[r['id']]  = r }
      (@data['levels'] || []).each { |l| @levels[l['id']] = l }

      validate
    end

    def self.load(path)
      new(path)
    end

    # -- akses dasar -----------------------------------------------------
    def project
      @data['meta'] || {}
    end

    def conventions
      @data['conventions'] || {}
    end

    def cost_policy
      @data['cost_policy'] || {}
    end

    def rate_file
      project['rate_file']
    end

    def level_list
      @levels.values
    end

    def room_list
      @rooms.values
    end

    def wall_list
      @walls.values
    end

    def level(id)
      @levels[id] || { 'id' => id, 'name' => id, 'elevation' => 0,
                       'wall_height' => conventions['wall_height_default'] || 3200 }
    end

    def wall_height(level_id)
      level(level_id)['wall_height'].to_f
    end

    def ceiling_height(room)
      ceil = room['ceiling'] || {}
      (ceil['height'] || (wall_height(room['level']) - (conventions['ceiling_drop_default'] || 400))).to_f
    end

    def elevation(level_id)
      level(level_id)['elevation'].to_f
    end

    def walls_of(level_id)
      wall_list.select { |w| w['level'] == level_id }
    end

    def rooms_of(level_id)
      room_list.select { |r| r['level'] == level_id }
    end

    def openings_of_wall(wall_id)
      @openings.select { |o| o['wall'] == wall_id }
    end

    def openings_in_room(room_id)
      @openings.select { |o| o['room'] == room_id }
    end

    def furniture_of(room_id)
      @furniture.select { |f| f['room'] == room_id }
    end

    # Tangga yang berangkat dari level ini (naik ke from_level -> to_level)
    def stairs_from(level_id)
      @stairs.select { |s| s['from_level'] == level_id }
    end

    def finish(code)
      @finishes[code] || { 'name' => code.to_s, 'boq_item' => '-' }
    end

    def floor_area_total
      @rooms.values.inject(0.0) { |sum, r| sum + PlanGeometry.polygon_area_mm2(r['polygon']) / 1_000_000.0 }
    end

    # -- validasi --------------------------------------------------------
    def validate
      @errors << 'Tidak ada level.' if @levels.empty?
      @errors << 'Tidak ada dinding.' if @walls.empty?
      @errors << 'Tidak ada ruang.' if @rooms.empty?

      @walls.each do |wid, w|
        unless @levels.key?(w['level'])
          @errors << "Dinding #{wid}: level '#{w['level']}' tidak dikenal."
        end
        if PlanGeometry.wall_length(w) < 1.0
          @errors << "Dinding #{wid}: panjang ~0."
        end
        @errors << "Dinding #{wid}: thickness harus > 0." if w['thickness'].to_f <= 0
      end

      @openings.each do |o|
        wall = @walls[o['wall']]
        if wall.nil?
          @errors << "Opening #{o['id']}: dinding '#{o['wall']}' tidak ada."
          next
        end
        len = PlanGeometry.wall_length(wall).to_mm
        if o['offset'].to_f < 0 || (o['offset'].to_f + o['width'].to_f) > len + 0.5
          @errors << "Opening #{o['id']}: offset+width (#{o['offset'].to_f + o['width'].to_f}) " \
                     "melebihi panjang dinding #{wall['id']} (#{len.round} mm)."
        end
        top = o['sill'].to_f + o['height'].to_f
        if top > wall_height(wall['level']) + 0.5
          @errors << "Opening #{o['id']}: sill+height melebihi tinggi dinding."
        end
      end

      @rooms.each do |rid, r|
        poly = r['polygon'] || []
        if poly.length < 3
          @errors << "Ruang #{rid}: poligon < 3 titik."
        end
        if r['floor_finish'] && !@finishes.key?(r['floor_finish'])
          @errors << "Ruang #{rid}: floor_finish '#{r['floor_finish']}' tidak ada di finishes."
        end
        if ceiling_height(r) > wall_height(r['level']) + 0.5
          @errors << "Ruang #{rid}: tinggi plafon melebihi tinggi dinding."
        end
      end

      @furniture.each do |f|
        dims = f['dims'] || []
        @errors << "Furnitur #{f['id']}: dims harus 3 angka." if dims.length != 3
        unless @rooms.key?(f['room'])
          @warnings << "Furnitur #{f['id']}: room '#{f['room']}' tidak ada (dilewati)."
        end
      end

      # Tangga: validasi struktur sama dengan spec.py Python (yang juga
      # memeriksa jejak tangga terhadap slab_void pelat lantai tujuan).
      @stairs.each do |s|
        sid = s['id'] || '?'
        fr = s['from_level']
        to = s['to_level']
        unless @levels.key?(fr)
          @errors << "Tangga #{sid}: from_level '#{fr}' tidak dikenal."
          next
        end
        unless @levels.key?(to)
          @errors << "Tangga #{sid}: to_level '#{to}' tidak dikenal."
          next
        end
        @errors << "Tangga #{sid}: from_level dan to_level sama ('#{fr}')." if fr == to
        z_from = elevation(fr)
        z_to = elevation(to)
        if z_to <= z_from
          @errors << "Tangga #{sid}: elevasi tujuan (#{z_to.round}) tidak di atas asal (#{z_from.round})."
        end
        width = s['width_mm'] ? s['width_mm'].to_f : 900.0
        @errors << "Tangga #{sid}: width_mm harus > 0." if width <= 0
        riser_t = s['riser_mm'] ? s['riser_mm'].to_f : 170.0
        tread = s['tread_mm'] ? s['tread_mm'].to_f : 250.0
        if riser_t <= 0 || tread <= 0
          @errors << "Tangga #{sid}: riser_mm/tread_mm harus > 0."
        end
      end
    end

    def valid?
      @errors.empty?
    end

    def summary
      fmt = ->(v) { format('%.2f', v) }
      text = "#{project['name'] || 'Proyek'} - #{level_list.length} lantai, #{@rooms.length} ruang, " \
             "#{fmt.call(floor_area_total)} m2, #{@walls.length} dinding, " \
             "#{@openings.count { |o| o['kind'] == 'door' }} pintu, " \
             "#{@openings.count { |o| o['kind'] == 'window' }} jendela, " \
             "#{@furniture.length} item furnitur"
      text += ", #{@stairs.length} tangga" if @stairs.any?
      text
    end
  end
end
