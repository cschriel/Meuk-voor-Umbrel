require 'yaml'
require 'date'
root = File.expand_path('../..', __dir__)
load_yaml = ->(path) { YAML.safe_load_file(path, permitted_classes: [Date, Time], aliases: true) }
store = load_yaml.call(File.join(root, 'umbrel-app-store.yml'))
abort 'App store manifest is empty' unless store.is_a?(Hash) && store['id'].is_a?(String)
apps = Dir.glob(File.join(root, '*/umbrel-app.yml')).sort
abort 'No app manifests' if apps.empty?
apps.each do |path|
  dir = File.dirname(path)
  manifest = load_yaml.call(path)
  abort "Invalid app id: #{path}" unless manifest['id'] == File.basename(dir)
  abort "Invalid version: #{path}" unless manifest['version'].is_a?(String) && manifest['version'].match?(/\A\d+\.\d+\.\d+(?:\.\d+)?\z/)
  services = load_yaml.call(File.join(dir, 'docker-compose.yml')).fetch('services')
  abort "No services: #{path}" unless services.is_a?(Hash) && !services.empty?
  services.each do |name, service|
    next if name == 'app_proxy' && !service.key?('image')
    image = service.fetch('image')
    abort "Unpinned image: #{path} #{name}" unless image.is_a?(String) && image.match?(/@sha256:[0-9a-f]{64}\z/)
  end
  puts "Validated #{manifest['id']} #{manifest['version']}"
end
