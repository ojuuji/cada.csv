# frozen_string_literal: true

require "jekyll"

module Jekyll
  module Tags
    class Bom < Liquid::Tag
      def initialize(tag_name, markup, tokens)
        super

        args = markup.split(" ")
        raise SyntaxError, "#{@tag_name}: invalid tag markup: #{@markup.inspect}" if args.size != 2

        @set = args[0]
        $img = args[1]
      end

      def render(_context)
        "https://cdn.cadacsv.com/sets/#{@set}/bom/#{$img}"
      end

      Liquid::Template.register_tag("bom", self)
    end

    class Ca < Liquid::Tag
      def render(_context)
        "CaDA"
      end

      Liquid::Template.register_tag("ca", self)
    end

    class CC < Liquid::Tag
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

    class Set < Liquid::Tag
      def render(_context)
        %(<a href="/sets/#{@markup}">#{@markup}</a>)
      end

      Liquid::Template.register_tag("set", self)
    end
  end
end
