#-----------------------------------------------------------------------------
# takeoff.rb - quantity takeoff langsung dari MODEL (bukan dari spec).
#
# Gunanya: membuktikan model dan RAB sinkron. Kalau drafter mengedit model
# secara manual, angka takeoff model akan berbeda dari spec - dan itu justru
# informasi yang kita butuhkan (deteksi drift). CSV hasilnya bisa dibuka di
# Excel dan dipivot per level / ruang / kelas IFC.
#-----------------------------------------------------------------------------

require 'csv'

module InteriorAutoGen
  module Takeoff
    module_function

    def collect(model)
      rows = []
      walk(model.entities, rows)
      rows
    end

    def walk(entities, rows)
      entities.each do |e|
        next unless e.is_a?(Sketchup::Group) || e.is_a?(Sketchup::ComponentInstance)
        # Instance komponen .skp ikut terhitung (sebelumnya hanya grup)
        dict = e.attribute_dictionary(Dict::AUTOGEN)
        if dict && dict['kind'] && dict['kind'] != 'level_container'
          rows << row_for(e, dict)
        end
        walk(e.entities, rows) if e.is_a?(Sketchup::Group)
      end
      rows
    end

    def row_for(entity, dict)
      kind = dict['kind']
      area_m2 = 0.0
      volume_m3 = 0.0
      begin
        bb = entity.bounds
        if kind == 'wall'
          # volume geometris / ketebalan = luas bidang dinding (dua sisi)
          volume_m3 = entity.respond_to?(:volume) ? entity.volume.to_f * 0.0254**3 : 0.0
          thickness_m = dict['thickness_mm'].to_f / 1000.0
          area_m2 = thickness_m > 0 ? 2.0 * volume_m3 / thickness_m : 0.0
        elsif %w[floor_finish ceiling_finish wall_panel wall_skin].include?(kind)
          area_m2 = face_area_m2(entity)
        elsif kind == 'stair'
          volume_m3 = entity.respond_to?(:volume) ? entity.volume.to_f * 0.0254**3 : 0.0
        end
      rescue StandardError
        # biarkan 0 - tetap dicatat
      end

      {
        element_id: dict['element_id'].to_s,
        kind: kind,
        ifc_class: e_ifc(entity),
        level: dict['level'].to_s,
        room: dict['room'].to_s,
        boq_item: dict['boq_item'].to_s,
        name: entity.name.to_s,
        area_m2: area_m2.round(3),
        volume_m3: volume_m3.round(4),
        report: 'model'
      }
    end

    def e_ifc(entity)
      d = entity.attribute_dictionary(Dict::IFC)
      d ? d['ifc_entity'].to_s : ''
    end

    # 1 inci^2 = 0.00064516 m2 (SketchUp: Face#area mengembalikan luas dalam inci^2)
    IN2_TO_M2 = 0.00064516

    def face_area_m2(group)
      total = 0.0
      group.entities.grep(Sketchup::Face).each { |f| total += f.area.to_f * IN2_TO_M2 }
      total
    end

    def export_csv(model, path)
      rows = collect(model)
      CSV.open(path, 'w') do |csv|
        csv << %w[element_id kind ifc_class level room boq_item name area_m2 volume_m3 report]
        rows.each do |r|
          csv << [r[:element_id], r[:kind], r[:ifc_class], r[:level], r[:room],
                  r[:boq_item], r[:name], r[:area_m2], r[:volume_m3], r[:report]]
        end
      end
      { path: path, rows: rows.length }
    end

    # Bandingkan takeoff model dengan hitungan spec (laporan drift)
    def compare(model, spec)
      rows = collect(model)
      model_wall_area = rows.select { |r| r[:kind] == 'wall' }
                            .inject(0.0) { |s, r| s + r[:area_m2].to_f }
      spec_wall_area = 0.0
      spec.wall_list.each do |w|
        len = PlanGeometry.wall_length(w).to_mm / 1000.0
        h = spec.wall_height(w['level']) / 1000.0
        spec_wall_area += 2.0 * len * h
      end

      model_floor = rows.select { |r| r[:kind] == 'floor_finish' }
                        .inject(0.0) { |s, r| s + r[:area_m2].to_f }
      spec_floor = spec.floor_area_total

      {
        elements: rows.length,
        walls: { model: model_wall_area.round(2), spec: spec_wall_area.round(2) },
        floors: { model: model_floor.round(2), spec: spec_floor.round(2) },
        furniture: rows.count { |r| r[:kind] == 'furniture' || r[:kind].to_s =~ /wardrobe|bed|sofa|kitchen/ }
      }
    end
  end
end
