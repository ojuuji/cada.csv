# frozen_string_literal: true

require "jekyll"

module Jekyll
  class CcPage < PageWithoutAFile
    def initialize(site, base, dir, name)
      super
      self.data['nav_exclude'] = true
      self.data['has_toc'] = false  # 30% generation speed up
    end
  end

  class SetPageGenerator < Generator
    def generate(site)
      site.data['sets'].each do |set|
        site.pages << SetPage.new(site, set)
      end
    end
  end

  class SetPage < CcPage
    def initialize(site, set)
      super(site, site.source, "sets/#{set['set_num']}", 'index.html')
      self.data['layout'] = 'set'
      self.data['type'] = 'set'
      self.data['title'] = set['set_num']
      self.data['set'] = set
    end
  end

  class SetVersionPageGenerator < Generator
    def generate(site)
      site.data['sets'].each do |set|
        set['versions'].each do |version|
          site.pages <<  SetVersionPage.new(site, set, version)
        end
      end
    end
  end

  class SetVersionPage < CcPage
    def initialize(site, set, version)
      super(site, site.source, "sets/#{set['set_num']}/#{version['version']}", 'index.html')
      self.data['layout'] = 'set_version'
      self.data['type'] = 'set_version'
      self.data['title'] = "#{set['set_num']}/#{version['version']}"
      self.data['set'] = set.merge(version)
    end
  end

  class PiecePageGenerator < Generator
    def generate(site)
      site.data['pieces'].each do |piece|
        site.pages << PiecePage.new(site, piece)
      end
    end
  end

  class PiecePage < CcPage
    def initialize(site, piece)
      super(site, site.source, "pieces/#{piece['piece_num']}", 'index.html')
      self.data['layout'] = 'piece'
      self.data['type'] = 'piece'
      self.data['title'] = piece['piece_num']
      self.data['piece'] = piece
    end
  end
end
