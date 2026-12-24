#!/usr/bin/env ruby
#-----------------------------------------------------------------------------
# run_mock_test.rb - menjalankan seluruh logika ekstensi di atas mock API.
#
#   ruby sketchup/test/run_mock_test.rb spec/example-project.json
#
# Yang diperiksa:
#   - SpecReader memuat & memvalidasi spec asli
#   - Builder membuat semua dinding/bukaan/lantai/plafon/furnitur/dimensi
#   - jumlah subtract (bukaan) == jumlah opening di spec
#   - fallback segmentasi menghasilkan dinding utuh walau boolean dimatikan
#   - IfcTagger menanam kelas IFC untuk setiap elemen
#   - Scenes membuat scene tanpa error
#   - Takeoff mengembalikan baris sejumlah elemen model
#-----------------------------------------------------------------------------

require 'json'
require File.expand_path(File.join(File.dirname(__FILE__), 'mock_sketchup'))
require File.expand_path(File.join(File.dirname(__FILE__), '..', 'interior_autogen', 'plan_geometry'))
require File.expand_path(File.join(File.dirname(__FILE__), '..', 'interior_autogen', 'spec_reader'))
require File.expand_path(File.join(File.dirname(__FILE__), '..', 'interior_autogen', 'component_lib'))
require File.expand_path(File.join(File.dirname(__FILE__), '..', 'interior_autogen', 'builder'))
require File.expand_path(File.join(File.dirname(__FILE__), '..', 'interior_autogen', 'ifc_tagger'))
require File.expand_path(File.join(File.dirname(__FILE__), '..', 'interior_autogen', 'scenes'))
require File.expand_path(File.join(File.dirname(__FILE__), '..', 'interior_autogen', 'takeoff'))

include InteriorAutoGen

# ------------------------------------------------------------------ helper ---
def count_groups(model)
  n = 0
  walk = lambda do |ents|
    ents.each do |e|
      next unless e.is_a?(Sketchup::Group)
      n += 1
      walk.call(e.entities)
    end
  end
  walk.call(model.entities)
  n
end


spec_path = ARGV[0] || File.join(File.dirname(__FILE__), '..', '..', 'spec', 'example-project.json')

failures = []
check = lambda do |label, condition, detail = ''|
  if condition
    puts "  OK   #{label} #{detail}"
  else
    puts "  FAIL #{label} #{detail}"
    failures << label
  end
end

puts "\n=== 1. SpecReader ==="
spec = SpecReader.new(spec_path)
check.call('spec valid', spec.valid?, spec.errors.first.to_s)
check.call('ringkasan', true, spec.summary)

model = Sketchup::Model.new
Sketchup.active_model = model

puts "\n=== 2. Builder (mode boolean) ==="
builder = Builder.new(model, spec, dimensions: true, furniture: true).run
stats = builder.stats
spec_doors = spec.openings.length
check.call('dinding dibuat', stats[:walls] == spec.wall_list.length,
           "#{stats[:walls]}/#{spec.wall_list.length}")
check.call('bukaan dipotong', stats[:openings] == spec_doors, "#{stats[:openings]}/#{spec_doors}")
check.call('lantai dibuat', stats[:floors] == spec.room_list.length,
           "#{stats[:floors]}/#{spec.room_list.length}")
check.call('plafon dibuat', stats[:ceilings] == spec.room_list.length,
           "#{stats[:ceilings]}/#{spec.room_list.length}")
check.call('furnitur dibuat', stats[:furniture] == spec.furniture.length,
           "#{stats[:furniture]}/#{spec.furniture.length}")
check.call('dimensi dibuat', stats[:dimensions] > 0, stats[:dimensions].to_s)
check.call('tanpa fallback', stats[:walls_fallback] == 0, "fallback=#{stats[:walls_fallback]}")

puts "\n=== 3. Builder (paksa fallback: tanpa boolean) ==="
model2 = Sketchup::Model.new
Sketchup.active_model = model2
# sembunyikan subtract -> mensimulasikan SketchUp yang tidak bisa boolean
Sketchup::Group.send(:alias_method, :subtract_orig, :subtract)
Sketchup::Group.send(:define_method, :subtract) { |_tool| raise 'boolean tidak didukung' }
builder2 = Builder.new(model2, spec, dimensions: false, furniture: false).run
walls_with_openings = spec.wall_list.count { |w| spec.openings_of_wall(w['id']).any? }
check.call('fallback dipakai pada dinding berbukaan',
           builder2.stats[:walls_fallback] == walls_with_openings,
           "#{builder2.stats[:walls_fallback]}/#{walls_with_openings} dinding")
parts = count_groups(model2)
check.call('dinding terpecah jadi beberapa bagian', parts > spec.wall_list.length,
           "#{parts} grup")
Sketchup::Group.send(:alias_method, :subtract, :subtract_orig)

puts "\n=== 4. IfcTagger ==="
Sketchup.active_model = model
count = IfcTagger.tag(model.entities, project_id: 'PRJ-2026-014')
tally = IfcTagger.summarize(model)
check.call('elemen tertag', count >= spec.wall_list.length + spec.openings.length + spec.furniture.length,
           "#{count} elemen")
check.call('IfcWallStandardCase ada', tally['IfcWallStandardCase'].to_i > 0, tally.inspect)
check.call('IfcDoor/IfcWindow ada', (tally['IfcDoor'].to_i + tally['IfcWindow'].to_i) > 0)
if spec.furniture.any?
  check.call('IfcFurniture/Sanitary ada',
             (tally['IfcFurniture'].to_i + tally['IfcSanitaryTerminal'].to_i +
              tally['IfcFurnishingElement'].to_i) > 0)
else
  check.call('IfcFurniture/Sanitary ada', true, 'spec tanpa furnitur - dilewati')
end
guid = IfcTagger.global_id('PRJ-2026-014-W01')
check.call('IFC GlobalId 22 karakter', guid.length == 22, guid)

puts "\n=== 5. Scenes ==="
pages = Scenes.build(model, spec)
check.call('scene dibuat', pages.compact.length >= 6, "#{pages.compact.length} scene")
check.call('scene denah ada', model.pages['01-Denah'] != nil)

puts "\n=== 6. Takeoff ==="
rows = Takeoff.collect(model)
cmp = Takeoff.compare(model, spec)
check.call('takeoff mengembalikan baris', rows.length >= spec.wall_list.length, "#{rows.length} baris")
check.call('luas lantai model dekat dengan spec',
           (cmp[:floors][:model] - cmp[:floors][:spec]).abs < 5.0,
           "model #{cmp[:floors][:model]} vs spec #{cmp[:floors][:spec]}")

puts "\n=== 7. Export (mock) ==="
ok = model.export('/tmp/test-export.dxf', page: '01-Denah')
check.call('export dipanggil', ok && model.exports.length == 1)

puts "\n=== 8. Tangga & skin (spec dua lantai) ==="
demo_path = File.join(File.dirname(__FILE__), '..', '..', 'spec', 'projects',
                      'demo-rumah-dua-lantai.json')
demo = SpecReader.new(demo_path)
check.call('spec dua lantai valid', demo.valid?, demo.errors.first.to_s)
check.call('tangga terbaca dari spec', demo.stairs_from('L1').length == 1)
check.call('ringkasan menyebut tangga', demo.summary.include?('1 tangga'))

geom = PlanGeometry.stair_geometry(demo.stairs.first,
                                   demo.elevation('L1'), demo.elevation('L2'))
check.call('geometri tangga == Python (20 riser x 166 mm)',
           geom['n_risers'] == 20 && geom['n_treads'] == 19)
check.call('run tangga 4750 mm', (geom['run_mm'] - 4750).abs < 0.01)
check.call('riser aktual 166 mm', (geom['riser_mm'] - 166.0).abs < 0.01)
check.call('pembulatan half-even (20.5 -> 20, 19.5 -> 20)',
           PlanGeometry.round_half_even(20.5) == 20 &&
           PlanGeometry.round_half_even(19.5) == 20)

model3 = Sketchup::Model.new
Sketchup.active_model = model3
b3 = Builder.new(model3, demo, dimensions: false, furniture: false,
                 wall_skins: true).run
check.call('tangga dibangun', b3.stats[:stairs] == 1, b3.stats.inspect)
check.call('skin finishing dibuat', b3.stats[:wall_skins] > 10,
           b3.stats[:wall_skins].to_s)

names = []
walk_names = lambda do |ents|
  ents.each do |e|
    names << e.name if e.is_a?(Sketchup::Group)
    walk_names.call(e.entities) if e.is_a?(Sketchup::Group)
  end
end
walk_names.call(model3.entities)
check.call('grup Stair_TG-01 ada', names.include?('Stair_TG-01'))
check.call('grup Skin_R01_CAT-INT ada', names.include?('Skin_R01_CAT-INT'))

model4 = Sketchup::Model.new
Sketchup.active_model = model4
b4 = Builder.new(model4, demo, dimensions: false, furniture: false).run
check.call('skin mati secara default', b4.stats[:wall_skins] == 0)
check.call('tangga tetap dibangun tanpa opsi skin', b4.stats[:stairs] == 1)

puts "\n=== 9. Library komponen .skp ==="
require 'tmpdir'
lib_dir = Dir.mktmpdir('autogen-lib')
# Berkas .skp stand-in untuk tes: mock Definitions#load membaca nama dari JSON
File.write(File.join(lib_dir, 'sofa.skp'),
           JSON.generate({ 'name' => 'Sofa Uji',
                           'description' => 'komponen tes library .skp' }))
File.write(File.join(lib_dir, 'components.json'),
           JSON.generate({ 'components' => {
             'sofa' => { 'file' => 'sofa.skp', 'name' => 'Sofa Uji' } } }))
ComponentLib.library_path = lib_dir

contoh = SpecReader.new(File.join(File.dirname(__FILE__), '..', '..', 'spec',
                                   'example-project.json'))
model5 = Sketchup::Model.new
Sketchup.active_model = model5
b5 = Builder.new(model5, contoh, dimensions: false).run
insts = []
collect = lambda do |ents|
  ents.each do |e|
    insts << e if e.is_a?(Sketchup::ComponentInstance)
    collect.call(e.entities) if e.is_a?(Sketchup::Group)
  end
end
collect.call(model5.entities)
check.call('sofa dari library .skp menjadi instance', insts.length == 1,
           "#{insts.length} instance")
check.call('definisi instance dari library',
           insts.length == 1 && insts.first.definition.name == 'Sofa Uji')
check.call('definisi dimuat sekali', model5.definitions.size == 1,
           "size=#{model5.definitions.size}")
sofa = contoh.furniture.find { |f| f['type'] == 'sofa' }
if sofa && insts.length == 1
  origin = insts.first.transformation.args[0]
  check.call('instance ditempatkan di posisi spec',
             origin.is_a?(Geom::Point3d) &&
             (origin.x * 25.4 - sofa['position'][0].to_f).abs < 0.1 &&
             (origin.y * 25.4 - sofa['position'][1].to_f).abs < 0.1)
end
check.call('furnitur parametrik tetap lengkap',
           b5.stats[:furniture] == contoh.furniture.length)

tagged5 = IfcTagger.tag(model5.entities, project_id: 'UJI-LIB')
tally5 = IfcTagger.summarize(model5)
check.call('instance .skp bisa ditag IFC', tagged5 > 0 && tally5['IfcFurniture'].to_i > 0)
rows5 = Takeoff.collect(model5)
check.call('takeoff memuat instance komponen',
           rows5.any? { |r| r[:kind] == 'sofa' })

ComponentLib.library_path = File.join(File.dirname(__FILE__), '..', 'components')

puts "\n#{'=' * 60}"
if failures.empty?
  puts 'SEMUA TES LULUS'
  exit 0
else
  puts "#{failures.length} TES GAGAL: #{failures.join(', ')}"
  exit 1
end

