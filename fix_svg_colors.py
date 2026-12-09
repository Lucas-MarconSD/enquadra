import os
import glob

def fix_svg_colors():
    icons_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "icons")
    svg_files = glob.glob(os.path.join(icons_dir, "*.svg"))
    
    count = 0
    for svg_file in svg_files:
        with open(svg_file, 'r', encoding='utf-8') as f:
            content = f.read()
            
        if 'currentColor' in content:
            # Substituir currentColor pela cor primária do texto do tema escuro
            new_content = content.replace('currentColor', '#E0E0E0')
            
            with open(svg_file, 'w', encoding='utf-8') as f:
                f.write(new_content)
            count += 1
            print(f"Fixed {os.path.basename(svg_file)}")
            
    print(f"Fixed {count} SVG files.")

if __name__ == '__main__':
    fix_svg_colors()
