# frozen_string_literal: true

Jekyll::Hooks.register :site, :post_write do |site|
  system("npx pagefind --site #{site.dest}")
end
