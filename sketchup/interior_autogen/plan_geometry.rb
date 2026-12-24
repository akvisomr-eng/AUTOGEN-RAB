#-----------------------------------------------------------------------------
# plan_geometry.rb - matematika 2D yang HARUS identik dengan versi Python
# (python/autogen/geometry.py). Kalau salah satu berubah, ubah keduanya.
#
# Konvensi:
#   * spec dalam milimeter, sumbu XY, Z ke atas
#   * offset opening diukur dari titik A sepanjang centerline dinding
#   * tengah opening = offset + width/2
#   * normal kiri = (-uy, ux)
#-----------------------------------------------------------------------------

module InteriorAutoGen
  module PlanGeometry
    module_function

    # [x, y] mm -> Geom::Point3d (SketchUp: 1 unit = 1 inch, .mm mengonversi)
    def point(arr, z = 0.0)
      Geom::Point3d.new(arr[0].to_f.mm, arr[1].to_f.mm, z.to_f.mm)
    end

    def unit(a, b)
      v = Geom::Vector3d.new(b.x - a.x, b.y - a.y, 0)
      len = v.length
      len.zero? ? Geom::Vector3d.new(1, 0, 0) : Geom::Vector3d.new(v.x / len, v.y / len, 0)
    end

    def left_normal(u)
      Geom::Vector3d.new(-u.y, u.x, 0)
    end

    def wall_length(wall)
      a = point(wall['a'])
      b = point(wall['b'])
      a.distance(b)
    end

    # Posisi tengah opening dalam koordinat dunia (mm -> Length)
    def opening_center(wall, opening)
      a  = point(wall['a'])
      u  = unit(a, point(wall['b']))
      d  = (opening['offset'].to_f + opening['width'].to_f / 2.0).mm
      a + Geom::Vector3d.new(u.x * d, u.y * d, 0)
    end

    def polygon_area_mm2(poly)
      s = 0.0
      n = poly.length
      n.times do |i|
        x1, y1 = poly[i][0].to_f, poly[i][1].to_f
        x2, y2 = poly[(i + 1) % n][0].to_f, poly[(i + 1) % n][1].to_f
        s += x1 * y2 - x2 * y1
      end
      s.abs / 2.0
    end

    def polygon_perimeter_mm(poly)
      s = 0.0
      poly.length.times do |i|
        a = poly[i]
        b = poly[(i + 1) % poly.length]
        s += Math.sqrt((b[0].to_f - a[0].to_f)**2 + (b[1].to_f - a[1].to_f)**2)
      end
      s
    end

    def polygon_centroid(poly)
      a = polygon_area_mm2(poly)
      if a < 1e-6
        xs = poly.map { |p| p[0].to_f }
        ys = poly.map { |p| p[1].to_f }
        return [xs.inject(:+) / xs.length, ys.inject(:+) / ys.length]
      end
      cx = 0.0
      cy = 0.0
      poly.length.times do |i|
        x1, y1 = poly[i][0].to_f, poly[i][1].to_f
        x2, y2 = poly[(i + 1) % poly.length][0].to_f, poly[(i + 1) % poly.length][1].to_f
        cr = x1 * y2 - x2 * y1
        cx += (x1 + x2) * cr
        cy += (y1 + y2) * cr
      end
      [cx / (6.0 * a), cy / (6.0 * a)]
    end

    # Pembulatan ala Python round() (half-to-even / banker's rounding).
    # Ruby Float#round biasa membulatkan 0.5 ke atas — untuk jumlah riser
    # itu bisa meleset satu anak tangga dari hitungan BOQ Python pada kasus
    # setengah persis, jadi samakan di sini.
    def round_half_even(x)
      f = x.floor
      diff = x - f
      return f if diff < 0.5
      return f + 1 if diff > 0.5

      f.even? ? f : f + 1
    end

    # Geometri tangga lurus — identik dengan autogen.core.stairs.compute_stair
    # (python/autogen/core/stairs.py): riser aktual = tinggi lantai / n_riser
    # dengan n_riser dari riser target. `steps` berisi sudut anak tangga
    # dalam mm dunia (x, y) dan tinggi puncaknya (z_top, absolut).
    def stair_geometry(stair, z_from, z_to)
      height = z_to.to_f - z_from.to_f
      width = stair['width_mm'].to_f
      width = 900.0 if width <= 0
      riser_target = stair['riser_mm'].to_f
      riser_target = 170.0 if riser_target <= 0
      tread = stair['tread_mm'].to_f
      tread = 250.0 if tread <= 0

      n_risers = [2, round_half_even(height / riser_target)].max
      riser = height / n_risers
      n_treads = n_risers - 1
      run = n_treads * tread

      sx, sy = (stair['start'] || [0, 0]).map { |v| v.to_f }
      bearing = (stair['bearing_deg'] || 0).to_f
      ang = bearing * Math::PI / 180.0
      ux, uy = Math.cos(ang), Math.sin(ang) # arah naik
      # titik pada jarak `along` (arah naik) dan `side` (tegak lurus lebar)
      rotate = lambda do |along, side|
        [sx + ux * along - uy * side, sy + uy * along + ux * side]
      end

      steps = []
      n_treads.times do |i|
        d0 = i * tread
        d1 = (i + 1) * tread
        steps << {
          'index' => i + 1,
          'corners' => [rotate.call(d0, -width / 2.0), rotate.call(d1, -width / 2.0),
                        rotate.call(d1, width / 2.0), rotate.call(d0, width / 2.0)],
          'z_top' => z_from.to_f + (i + 1) * riser
        }
      end

      {
        'id' => stair['id'], 'n_risers' => n_risers, 'riser_mm' => riser,
        'n_treads' => n_treads, 'tread_mm' => tread, 'run_mm' => run,
        'width_mm' => width, 'start' => [sx, sy], 'bearing_deg' => bearing,
        'z_from_mm' => z_from.to_f, 'z_to_mm' => z_to.to_f,
        'height_mm' => height, 'steps' => steps
      }
    end

    # Persegi panjang berputar (untuk footprint furnitur) -> 4 titik
    def rotated_rect(center, width, depth, rotation_deg)
      rad = rotation_deg.to_f * Math::PI / 180.0
      ca = Math.cos(rad)
      sa = Math.sin(rad)
      hw = width.to_f / 2.0
      hd = depth.to_f / 2.0
      [[-hw, -hd], [hw, -hd], [hw, hd], [-hw, hd]].map do |x, y|
        [center[0].to_f + x * ca - y * sa, center[1].to_f + x * sa + y * ca]
      end
    end
  end
end
