# encoding: UTF-8
# Claude Bridge: polls an inbox folder and evaluates each *.rb file against the
# currently open model. Every command is one undo step (Ctrl+Z reverts it).
# Results (return value, puts output, errors) go to outbox/<id>.json.
require 'sketchup.rb'
require 'stringio'
require 'json'

module ClaudeBridge
  ROOT     = 'C:/Users/Public/sketchup-bridge'.freeze
  INBOX    = File.join(ROOT, 'inbox').freeze
  OUTBOX   = File.join(ROOT, 'outbox').freeze
  INTERVAL = 0.3

  # Shared state that survives between commands: $claude[:anything] = ...
  $claude ||= {}

  # Commands are evaluated inside an instance of this class, with handy locals.
  class Context
    def initialize(model)
      @model = model
    end

    def get_binding
      model = @model
      ents  = model.active_entities
      sel   = model.selection
      mats  = model.materials
      defs  = model.definitions
      layers = model.layers
      [model, ents, sel, mats, defs, layers] # silence unused warnings
      binding
    end
  end

  def self.running?
    !@timer.nil?
  end

  def self.start
    return if @timer
    [ROOT, INBOX, OUTBOX].each { |d| Dir.mkdir(d) unless File.directory?(d) }
    @busy = false
    @beat = 0
    @timer = UI.start_timer(INTERVAL, true) { tick }
    puts "[ClaudeBridge] started, watching #{INBOX}"
  end

  def self.stop
    UI.stop_timer(@timer) if @timer
    @timer = nil
    puts '[ClaudeBridge] stopped'
  end

  def self.tick
    return if @busy # outside begin/ensure so a nested tick can't clear @busy
    begin
      @busy = true
      heartbeat
      Dir.glob(File.join(INBOX, '*.rb')).sort.each { |f| run_file(f) }
    rescue Exception => e
      puts "[ClaudeBridge] tick error: #{e.class}: #{e.message}"
    ensure
      @busy = false
    end
  end

  def self.heartbeat
    @beat += 1
    return unless @beat % 6 == 1 # about every 2 seconds
    model = Sketchup.active_model
    write_json(File.join(OUTBOX, '_alive.json'),
               'time' => Time.now.to_s,
               'sketchup' => Sketchup.version,
               'model_title' => model ? model.title : nil,
               'model_path' => model ? model.path : nil)
  end

  def self.run_file(path)
    id = File.basename(path, '.rb')
    code = File.binread(path).force_encoding('UTF-8').sub(/\A\uFEFF/, '')
    File.delete(path)
    model = Sketchup.active_model
    result = { 'id' => id, 'ok' => true }
    out = StringIO.new
    old_stdout = $stdout
    # A script that opens its own operation must not be nested inside ours:
    # nested start/abort/commit left the bridge stuck (2026-11-23).
    own_op = code.include?('start_operation')
    running = File.join(OUTBOX, '_running.json')
    write_json(running, 'id' => id, 'started' => Time.now.to_s)
    model.start_operation("Claude: #{id}", true) unless own_op
    begin
      $stdout = out
      value = eval(code, Context.new(model).get_binding, "#{id}.rb")
      model.commit_operation unless own_op
      result['value'] = clean(value.inspect)[0, 4000]
    rescue Exception => e
      model.abort_operation unless own_op
      result['ok'] = false
      result['error'] = clean("#{e.class}: #{e.message}")
      result['backtrace'] = (e.backtrace || []).first(8).map { |l| clean(l) }
    ensure
      $stdout = old_stdout
      File.delete(running) if File.exist?(running)
    end
    result['output'] = clean(out.string)[0, 20_000]
    write_json(File.join(OUTBOX, "#{id}.json"), result)
    puts "[ClaudeBridge] #{id}: #{result['ok'] ? 'ok' : result['error']}"
  end

  def self.clean(str)
    str.to_s.dup.force_encoding('UTF-8').scrub('?')
  end

  # Write via temp file + rename so the reader never sees a half-written file.
  def self.write_json(path, hash)
    tmp = "#{path}.tmp"
    File.open(tmp, 'wb') { |f| f.write(JSON.pretty_generate(hash)) }
    File.delete(path) if File.exist?(path)
    File.rename(tmp, path)
  end

  unless file_loaded?(__FILE__)
    menu = UI.menu('Extensions').add_submenu('Claude Bridge')
    toggle = menu.add_item('브리지 켜기/끄기') { running? ? stop : start }
    menu.set_validation_proc(toggle) { running? ? MF_CHECKED : MF_UNCHECKED }
    menu.add_item('작업 폴더 열기') { UI.openURL("file:///#{ROOT}") }
    start
    file_loaded(__FILE__)
  end
end
