#-----------------------------------------------------------------------------
# Interior AutoGen untuk SketchUp 2022
#
# File ini adalah entry point ekstensi (.rbz). Isinya hanya registrasi;
# seluruh logika ada di folder interior_autogen/.
#
# Cara install:
#   1. Window > Extension Manager > Install Extension > pilih interior_autogen.rbz
#   2. Menu: Extensions > Interior AutoGen
#-----------------------------------------------------------------------------

require 'sketchup.rb'
require 'extensions.rb'

module InteriorAutoGen
  PLUGIN_ROOT = File.dirname(__FILE__)
  PLUGIN_DIR  = File.join(PLUGIN_ROOT, 'interior_autogen')
  VERSION     = '0.1.0'

  unless file_loaded?(__FILE__)
    ext = SketchupExtension.new('Interior AutoGen', File.join(PLUGIN_DIR, 'main.rb'))
    ext.description = 'Generator interior otomatis: baca project.spec.json (denah 2D + parameter ' \
                      'pekerjaan) lalu bangun model 3D, dimensi, tag IFC, takeoff BOQ, dan ' \
                      'export gambar 2D di SketchUp.'
    ext.version     = VERSION
    ext.creator     = 'Interior AutoGen'
    ext.copyright   = '2026'
    Sketchup.register_extension(ext, true)
    file_loaded(__FILE__)
  end
end
