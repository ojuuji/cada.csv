# frozen_string_literal: true

require "jekyll"

module Jekyll
  module Tags
    class Ca < Liquid::Tag
      def render(_context)
        "CaDA"
      end

      Liquid::Template.register_tag("ca", self)
    end

    class Cc < Liquid::Tag
      def render(context)
        site = context.registers[:site]
        %(<span class="text-mono fw-500">#{site.config["title"]}</span>)
      end

      Liquid::Template.register_tag("cc", self)
    end

    class Le < Liquid::Tag
      def render(_context)
        "Lego"
      end

      Liquid::Template.register_tag("le", self)
    end

    class IncludeGlob < Liquid::Tag
      def render(context)
        site = context.registers[:site]
        source = site.source

        Dir.glob(File.join(source, @markup.strip)).sort.map! { |file| File.read(file) }.join("\n")
      end

      Liquid::Template.register_tag("include_glob", self)
    end
  end
end
