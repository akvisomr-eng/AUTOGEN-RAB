#!/usr/bin/env ruby
#-----------------------------------------------------------------------------
# build_rbz.rb - paketkan ekstensi menjadi file .rbz (sebenarnya hanya ZIP)
#   ruby tools/build_rbz.rb
# Hasil: dist/interior_autogen-<versi>.rbz
#-----------------------------------------------------------------------------
require 'fileutils'
root = File.expand_path('..', File.dirname(__FILE__))
src  = File.join(root, 'sketchup')
dist = File.join(root, 'dist')
FileUtils.mkdir_p(dist)

# .rbz harus berisi interior_autogen.rb + folder interior_autogen/ di root arsip
files = [File.join(src, 'interior_autogen.rb')]
Dir.glob(File.join(src, 'interior_autogen', '**', '*')).each do |f|
  files << f if File.file?(f)
end

version = File.read(File.join(src, 'interior_autogen.rb'))[/VERSION\s*=\s*'([^']+)'/, 1] || '0.0.0'
tmp = File.join(dist, "_stage")
FileUtils.rm_rf(tmp)
FileUtils.mkdir_p(tmp)
files.each do |f|
  rel = f.sub(src + '/', '')
  target = File.join(tmp, rel)
  FileUtils.mkdir_p(File.dirname(target))
  FileUtils.cp(f, target)
end

rbz = File.join(dist, "interior_autogen-#{version}.rbz")
FileUtils.rm_f(rbz)
Dir.chdir(tmp) do
  # -r rekursif, -X tanpa atribut ekstra; zip tersedia di macOS/Linux
  system('zip', '-qr', rbz, '.')
end
FileUtils.rm_rf(tmp)
puts "OK: #{rbz} (#{files.length} file, #{(File.size(rbz) / 1024.0).round(1)} KB)"
