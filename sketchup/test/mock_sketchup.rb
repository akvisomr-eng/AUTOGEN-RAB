#-----------------------------------------------------------------------------
# mock_sketchup.rb - tiruan minimum SketchUp Ruby API.
#
# Tujuannya BUKAN menggantikan SketchUp, tapi menjalankan seluruh logika
# ekstensi (builder, tagger, scene, takeoff) di luar SketchUp agar error runtime
# (tipe Length, urutan argumen, method yang tidak ada) ketahuan sebelum
# dikirim ke user. File ini tidak ikut dipaketkan ke .rbz.
#-----------------------------------------------------------------------------

module Sketchup
  # ------------------------------------------------------------- Length ------
  class Length
    include Comparable
    attr_reader :inches

    def initialize(value)
      @inches = value.to_f
    end

    def to_f; @inches; end
    def to_inch; @inches; end
    def to_mm; @inches * 25.4; end
    def to_cm; @inches * 2.54; end
    def to_m; @inches * 0.0254; end
    def to_l; @inches; end

    def +(other); Length.new(@inches + num(other)); end
    def -(other); Length.new(@inches - num(other)); end
    def *(other); Length.new(@inches * num(other)); end
    def /(other); Length.new(@inches / num(other)); end
    def -@; Length.new(-@inches); end
    # SketchUp: angka telanjang diperlakukan sebagai inci, mis. 2.0 * 5.mm = 10 mm
    def coerce(other); [Length.new(other.to_f), self]; end
    def <=>(other); @inches <=> num(other); end
    def zero?; @inches.abs < 1e-9; end
    def to_s; format('%.1fmm', to_mm); end
    def inspect; to_s; end

    private

    def num(value)
      value.is_a?(Length) ? value.inches : value.to_f
    end
  end

  class Color
    attr_reader :r, :g, :b
    def initialize(r, g, b, _a = 255); @r, @g, @b = r, g, b; end
  end

  # ------------------------------------------------------------ Material -----
  class Material
    attr_accessor :color, :alpha, :name
    def initialize(name); @name = name; @attributes = {}; @alpha = 1.0; end
    def set_attribute(dict, k, v); (@attributes[dict] ||= {})[k] = v; end
    def get_attribute(dict, k, d = nil); (@attributes[dict] || {})[k] || d; end
  end

  class Materials
    include Enumerable
    def initialize; @list = {}; end
    def [](name); @list[name]; end
    def add(name)
      mat = Material.new(name)
      @list[name] = mat
      mat
    end
    def each(&block); @list.values.each(&block); end
    def size; @list.size; end
  end

  # ---------------------------------------------------------------- Layer ----
  class Layer
    attr_accessor :name, :visible
    def initialize(name); @name = name; @visible = true; end
  end

  class Layers
    include Enumerable
    def initialize
      @list = { 'Layer0' => Layer.new('Layer0') }
    end
    def [](key)
      return @list.values[key] if key.is_a?(Integer)
      @list[key]
    end
    def add(name)
      @list[name] ||= Layer.new(name)
      @list[name]
    end
    def each(&block); @list.values.each(&block); end
  end

  # ----------------------------------------------------------------- Face ----
  class Face
    attr_accessor :material
    attr_reader :normal, :vertices

    def initialize(points)
      @vertices = points
      @normal = Geom::Vector3d.new(0, 0, 1)
      @area = 0.0
    end

    def normal=(v); @normal = v; end
    def reverse!; @normal = Geom::Vector3d.new(-@normal.x, -@normal.y, -@normal.z); self; end
    def pushpull(_dist); true; end
    def valid?; true; end
    def area; Length.new(@area); end
    def set_area(v); @area = v; end
    def layer=(_l); true; end
    def material=(m); @material = m; end
  end

  # ------------------------------------------------------------- Component ----
  # hanya dipakai untuk pengecekan is_a?; generator kita tidak memakai instance
  class ComponentInstance
    def initialize; end
  end

  # --------------------------------------------------------------- Bounds ----
  class Bounds
    def initialize(min_pt, max_pt); @min = min_pt; @max = max_pt; end
    def width;  Length.new(@max.x - @min.x); end
    def height; Length.new(@max.y - @min.y); end
    def depth;  Length.new(@max.z - @min.z); end
  end

  # ------------------------------------------------------------------ Group --
  class Group
    attr_accessor :name, :layer, :material
    attr_reader :entities, :entityID, :transform_stack

    @@counter = 0

    def initialize(model, parent = nil)
      @@counter += 1
      @entityID = @@counter
      @model = model
      @parent = parent
      @attributes = {}
      @entities = Entities.new(model, self)
      @valid = true
      @subtract_count = 0
      model.register(self)
    end

    def set_attribute(dict, key, value)
      (@attributes[dict] ||= {})[key] = value
      true
    end

    def get_attribute(dict, key, default = nil)
      d = @attributes[dict]
      d && d.key?(key) ? d[key] : default
    end

    def attribute_dictionary(name, create = false)
      if create
        @attributes[name] ||= {}
      else
        @attributes[name]
      end
    end

    def attribute_dictionaries; @attributes; end
    def valid?; @valid; end
    def erase!; @valid = false; @model.unregister(self); true; end
    def transform!(_tr); @transformed = true; true; end
    def transformed?; @transformed == true; end
    def manifold?; true; end
    def volume; Length.new(1_000_000); end   # inci^3

    def subtract(tool)
      raise 'tool tidak valid' unless tool.respond_to?(:valid?) && tool.valid?
      @subtract_count += 1
      tool.erase!
      true
    end

    def subtract_count; @subtract_count; end

    def bounds
      xs = [0.0]
      ys = [0.0]
      zs = [0.0]
      Bounds.new(Geom::Point3d.new(xs.min, ys.min, zs.min),
                 Geom::Point3d.new(xs.max + 100, ys.max + 100, zs.max + 60))
    end

    def ==(other); other.is_a?(Group) && other.entityID == @entityID; end
  end

  # -------------------------------------------------------------- Entities ----
  class Entities
    include Enumerable

    def initialize(model, owner = nil)
      @model = model
      @owner = owner
      @list = []
    end

    def each(&block); @list.each(&block); end
    def to_a; @list.dup; end
    def size; @list.size; end

    def add_group
      grp = Group.new(@model, @owner)
      @list << grp
      grp
    end

    def add_face(points)
      pts = points.is_a?(Array) ? points : [points]
      return nil if pts.length < 3
      # cek degenerasi (3 titik segaris) seperti SketchUp
      a, b, c = pts[0], pts[1], pts[2]
      v1 = [(b.x - a.x), (b.y - a.y), (b.z - a.z)]
      v2 = [(c.x - a.x), (c.y - a.y), (c.z - a.z)]
      cx = v1[1] * v2[2] - v1[2] * v2[1]
      cy = v1[2] * v2[0] - v1[0] * v2[2]
      cz = v1[0] * v2[1] - v1[1] * v2[0]
      return nil if (cx.abs + cy.abs + cz.abs) < 1e-12
      face = Face.new(pts)
      # fan triangulation -> luas poligon planar sebenarnya
      area = 0.0
      (1...(pts.length - 1)).each do |i|
        b = pts[i]
        c = pts[i + 1]
        u1 = [(b.x - a.x), (b.y - a.y), (b.z - a.z)]
        u2 = [(c.x - a.x), (c.y - a.y), (c.z - a.z)]
        nx = u1[1] * u2[2] - u1[2] * u2[1]
        ny = u1[2] * u2[0] - u1[0] * u2[2]
        nz = u1[0] * u2[1] - u1[1] * u2[0]
        area += 0.5 * Math.sqrt(nx * nx + ny * ny + nz * nz)
      end
      face.set_area(area)
      @list << face
      face
    end

    def add_circle(center, _normal, radius, _segments = 24)
      # kembalikan "edge loop" tiruan
      raise 'radius negatif' if radius.respond_to?(:to_f) && radius.to_f.negative?
      [center]
    end

    def add_edges(a, b)
      edge = Edge.new(a, b)
      @list << edge
      edge
    end

    def add_dimension_linear(_p1, _p2, _offset)
      dim = Dimension.new
      @list << dim
      dim
    end

    def grep(klass); @list.select { |e| e.is_a?(klass) }; end
  end

  class Edge
    attr_accessor :layer, :start, :end
    def initialize(a, b)
      @start = a
      @end = b
      @layer = nil
    end

    def length
      Math.sqrt((@end.x - @start.x)**2 + (@end.y - @start.y)**2 + (@end.z - @start.z)**2)
    end
  end

  class Dimension
    attr_accessor :layer
  end

  # ------------------------------------------------------------------ View ----
  class View
    attr_accessor :camera
    attr_reader :images, :invalidated
    def initialize; @images = []; @invalidated = 0; end
    def invalidate; @invalidated += 1; end
    def zoom_extents; true; end
    def write_image(opts); @images << opts; true; end
  end

  class Camera
    attr_accessor :perspective, :height, :fov, :eye, :target, :up
    def initialize(eye, target, up)
      @eye = eye
      @target = target
      @up = up
      @perspective = true
    end
  end

  # ------------------------------------------------------------------ Page ----
  class Page
    attr_reader :name, :hidden_layers
    attr_accessor :camera
    def initialize(name, camera)
      @name = name
      @camera = camera
      @hidden_layers = []
    end
    def set_visibility(layer, visible)
      @hidden_layers << layer.name unless visible
      true
    end
  end

  class Pages
    include Enumerable
    def initialize; @list = {}; end
    def [](name); @list[name]; end
    def add(name)
      page = Page.new(name, nil)
      @list[name] = page
      page
    end
    def each(&block); @list.values.each(&block); end
    def size; @list.size; end
  end

  # ----------------------------------------------------------------- Model ----
  class Model
    attr_reader :entities, :layers, :materials, :pages, :active_view, :operations, :exports
    attr_accessor :active_layer

    def initialize
      @entities  = Entities.new(self)
      @layers    = Layers.new
      @materials = Materials.new
      @pages     = Pages.new
      @active_view = View.new
      @groups    = []
      @operations = []
      @exports   = []
      @definitions = nil
    end

    def register(group); @groups << group; end
    def unregister(group); @groups.delete(group); end
    def groups; @groups; end

    def start_operation(name, _disable_ui = false); @operations << [:start, name]; true; end
    def commit_operation; @operations << [:commit]; true; end
    def abort_operation; @operations << [:abort]; true; end

    def export(path, options = {})
      @exports << { path: path, options: options }
      true
    end

    def definitions; @definitions ||= { self => true }; end
  end

  class << self
    attr_accessor :active_model
  end
end

# ---------------------------------------------------------------- Geom --------
module Geom
  class Vector3d
    attr_reader :x, :y, :z
    def initialize(x = 0, y = 0, z = 0)
      @x = to_f_i(x); @y = to_f_i(y); @z = to_f_i(z)
    end
    def to_f_i(v); v.respond_to?(:to_f) ? v.to_f : v; end
    def length; Math.sqrt(@x * @x + @y * @y + @z * @z); end
    def normalize
      l = length
      return Vector3d.new(1, 0, 0) if l.zero?
      Vector3d.new(@x / l, @y / l, @z / l)
    end
    def +(o); Vector3d.new(@x + o.x, @y + o.y, @z + o.z); end
    def -(o); Vector3d.new(@x - o.x, @y - o.y, @z - o.z); end
    def *(s); Vector3d.new(@x * s.to_f, @y * s.to_f, @z * s.to_f); end
    def inspect; format('V(%.3f, %.3f, %.3f)', @x, @y, @z); end
  end

  class Point3d
    attr_reader :x, :y, :z
    def initialize(x = 0, y = 0, z = 0)
      @x = to_f_i(x); @y = to_f_i(y); @z = to_f_i(z)
    end
    def to_f_i(v); v.respond_to?(:to_f) ? v.to_f : v; end
    def +(vec); Point3d.new(@x + vec.x, @y + vec.y, @z + vec.z); end
    def -(other)
      if other.is_a?(Point3d)
        Vector3d.new(@x - other.x, @y - other.y, @z - other.z)
      else
        Point3d.new(@x - other.x, @y - other.y, @z - other.z)
      end
    end
    def distance(other)
      Sketchup::Length.new(Math.sqrt((@x - other.x)**2 + (@y - other.y)**2 + (@z - other.z)**2))
    end
    def inspect; format('P(%.1f, %.1f, %.1f)', @x * 25.4, @y * 25.4, @z * 25.4); end
  end

  class Transformation
    def self.new(*_args); super; end
    def initialize(*args); @args = args; end
    def *(other); self.class.new; end
    def self.rotation(*_args); new; end
  end
end

# ------------------------------------------------------- Numeric helpers ------
class Numeric
  def mm; Sketchup::Length.new(self / 25.4); end
  def cm; Sketchup::Length.new(self / 2.54); end
  def m;  Sketchup::Length.new(self * 1000.0 / 25.4); end
  def degrees; self * Math::PI / 180.0; end
  def to_m3
    # volume: 1 inci^3 = 25.4^3 mm^3 ... dikembalikan dalam m3
    self * 0.0254**3
  end
end

class Float
  def to_mm; self * 25.4; end if false   # SketchUp hanya punya ini di Length
end

# ------------------------------------------------------------------- UI ------
module UI
  def self.messagebox(text, _type = 0)
    puts "[UI.messagebox] #{text}"
    1
  end
  def self.openpanel(*_args); nil; end
  def self.savepanel(*_args); nil; end
  def self.select_directory(*_args); nil; end
end
