# frozen_string_literal: true

require "bootstrap"

Jekyll::Hooks.register :site, :after_init do |site|
  site.config["sass"] ||= {}
  site.config["sass"]["load_paths"] ||= []
  site.config["sass"]["load_paths"] << Bootstrap.stylesheets_path
end
