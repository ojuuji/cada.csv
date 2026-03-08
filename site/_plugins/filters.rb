# frozen_string_literal: true

require 'jekyll'
require 'set'

module Jekyll
  module CcFilters
    def parents(page)
      site  = @context.registers[:site]
      pages = site.pages

      parents = []
      visited = Set.new
      current_title = fetch_parent(page)

      loop do
        break if current_title.nil? || current_title.strip.empty?

        if visited.include?(current_title)
          Jekyll.logger.warn 'parents filter:', "Circular reference via #{current_title.inspect} parent"
          break
        end

        visited.add(current_title)

        parent = pages.find { |p| p.data.fetch('title', nil) == current_title }

        if parent.nil?
          Jekyll.logger.warn 'parents filter:', "Parent #{current_title.inspect} not found"
          break
        end

        parents.unshift(parent)
        current_title = fetch_parent(parent.data)
      end

      parents
    end

    private

    def fetch_parent(data)
      data.fetch('parent',  nil)
    end

  end

  Liquid::Template.register_filter(CcFilters)
end
