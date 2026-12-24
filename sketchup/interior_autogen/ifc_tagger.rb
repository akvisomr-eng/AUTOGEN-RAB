#-----------------------------------------------------------------------------
# ifc_tagger.rb - menanam data IFC ke setiap grup hasil generator.
#
# PENTING (baca docs/03-batas-teknis-sketchup.md):
# SketchUp Pro mengekspor IFC dengan membaca *classification* / attribute
# dictionary pada entity. Nama kunci di bawah mengikuti dictionary "IFC 2x3"
# yang dipakai exporter SketchUp; kalau versi SketchUp Anda memakai skema
# berbeda (IFC 4), cukup ubah TABLE/KEY di file ini - tidak perlu menyentuh
# geometri. Data kita sendiri selalu tersimpan di dictionary "AutoGen"
# sehingga tidak pernah hilang.
#-----------------------------------------------------------------------------

require 'digest'

module InteriorAutoGen
  module IfcTagger
    IFC_CHARS = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz_$'.freeze

    # kind (dari builder) -> kelas IFC + predefined type
    TABLE = {
      'wall'             => ['IfcWallStandardCase', 'SOLIDWALL'],
      'door'             => ['IfcDoor', 'DOOR'],
      'window'           => ['IfcWindow', 'WINDOW'],
      'floor_finish'     => ['IfcCovering', 'FLOORING'],
      'ceiling_finish'   => ['IfcCovering', 'CEILING'],
      'space'            => ['IfcSpace', 'INTERNAL'],
      'wardrobe'         => ['IfcFurnishingElement', 'USERDEFINED'],
      'kitchen_base'     => ['IfcFurnishingElement', 'USERDEFINED'],
      'wall_cabinet'     => ['IfcFurnishingElement', 'USERDEFINED'],
      'tv_cabinet'       => ['IfcFurnishingElement', 'USERDEFINED'],
      'wall_panel'       => ['IfcCovering', 'CLADDING'],
      'wall_skin'        => ['IfcCovering', 'CLADDING'],
      'stair'            => ['IfcStairFlight', 'NOTDEFINED'],
      'bed'              => ['IfcFurniture', 'BED'],
      'sofa'             => ['IfcFurniture', 'SOFA'],
      'desk'             => ['IfcFurniture', 'DESK'],
      'dining_set'       => ['IfcFurniture', 'TABLE'],
      'vanity'           => ['IfcSanitaryTerminal', 'WASHHANDBASIN'],
      'closet'           => ['IfcSanitaryTerminal', 'WCSEAT'],
      'shower'           => ['IfcSanitaryTerminal', 'SHOWER'],
      'furniture'        => ['IfcFurniture', 'NOTDEFINED']
    }.freeze

    module_function

    # ID IFC (22 karakter, deterministik dari element_id + kode proyek)
    def global_id(seed)
      num = Digest::MD5.hexdigest(seed.to_s).to_i(16)
      out = ''
      while num > 0
        out = IFC_CHARS[num % 64] + out
        num /= 64
      end
      out.rjust(22, '0')
    end

    def tag(entities, opts = {})
      count = 0
      entities.each do |e|
        next unless e.is_a?(Sketchup::Group) || e.is_a?(Sketchup::ComponentInstance)
        count += 1 if tag_entity(e, opts)
        if e.is_a?(Sketchup::Group)
          count += tag(e.entities, opts)
        end
      end
      count
    end

    def tag_entity(entity, opts = {})
      dict = entity.attribute_dictionary(Dict::AUTOGEN)
      return false if dict.nil?
      kind = dict['kind']
      return false if kind.nil? || kind == 'level_container' || kind == 'door_leaf'

      ifc_class, predefined = TABLE[kind] || ['IfcBuildingElementProxy', 'NOTDEFINED']
      element_id = dict['element_id'] || entity.entityID.to_s
      project_id = opts[:project_id] || 'PRJ'
      gid = global_id("#{project_id}-#{element_id}")

      ifc = entity.attribute_dictionary(Dict::IFC, true)
      ifc['ifc_entity']         = ifc_class
      ifc['ifc_global_id']      = gid
      ifc['ifc_name']           = entity.name.to_s.empty? ? element_id : entity.name
      ifc['ifc_predefined_type'] = predefined
      ifc['ifc_tag']            = element_id
      ifc['ifc_description']    = "AutoGen #{kind}"

      # property set umum
      common = entity.attribute_dictionary('Pset_AutoGenCommon', true)
      common['ElementId']  = element_id
      common['Kind']       = kind
      common['Level']      = dict['level'].to_s
      common['Room']       = dict['room'].to_s
      common['BOQItem']    = dict['boq_item'].to_s

      case kind
      when 'wall'
        pset = entity.attribute_dictionary('Pset_WallCommon', true)
        pset['Reference']   = entity.name.to_s
        pset['IsExternal']  = 'false'
        pset['LoadBearing'] = 'false'
      when 'door', 'window'
        pset = entity.attribute_dictionary('Pset_DoorWindowCommon', true)
        pset['Reference'] = element_id
        pset['Status']    = 'New'
      when 'floor_finish', 'ceiling_finish', 'wall_skin'
        pset = entity.attribute_dictionary('Pset_CoveringCommon', true)
        pset['Reference']       = dict['boq_item'].to_s
        pset['PredefinedType']  = predefined
      when 'stair'
        pset = entity.attribute_dictionary('Pset_StairFlightCommon', true)
        pset['Reference'] = element_id
      end

      entity.set_attribute(Dict::AUTOGEN, 'ifc_class', ifc_class)
      entity.set_attribute(Dict::AUTOGEN, 'ifc_guid', gid)
      true
    end

    # Ringkasan jumlah elemen per kelas IFC (untuk laporan di UI)
    def summarize(model)
      tally = Hash.new(0)
      walk = lambda do |ents|
        ents.each do |e|
          next unless e.is_a?(Sketchup::Group) || e.is_a?(Sketchup::ComponentInstance)
          d = e.attribute_dictionary(Dict::IFC)
          tally[d['ifc_entity']] += 1 if d && d['ifc_entity']
          walk.call(e.entities) if e.is_a?(Sketchup::Group)
        end
      end
      walk.call(model.entities)
      tally
    end
  end
end
