# encoding: UTF-8
require 'sketchup.rb'
require 'extensions.rb'

module ClaudeBridge
  EXTENSION = SketchupExtension.new('Claude Bridge', 'claude_bridge/main')
  EXTENSION.version = '1.0.0'
  EXTENSION.creator = 'Claude'
  EXTENSION.description = 'Runs Ruby commands dropped into C:/Users/Public/sketchup-bridge/inbox against the open model.'
  Sketchup.register_extension(EXTENSION, true)
end
