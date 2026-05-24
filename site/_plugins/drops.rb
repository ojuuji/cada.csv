# frozen_string_literal: true

require "jekyll"

module Jekyll
  module Drops
    class SiteDrop
      def pv_width
        @pv_width ||= @obj.data["pieces"]
          .lazy
          .map { |_, piece| piece.dig("preview", "width") }
          .find { |width| !width.nil? }
      end

      def pv_height
        @pv_height ||= @obj.data["pieces"]
          .lazy
          .map { |_, piece| piece.dig("preview", "height") }
          .find { |height| !height.nil? }
      end
    end
  end
end
