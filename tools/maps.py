import os, sys
os.chdir('/home/claude/work/hr'); sys.path.insert(0, '.')
import hr_maps as M
import matplotlib.pyplot as plt
from PIL import Image
out = '/home/claude/work/app/maps/'
for kind in ['t', 'n', 'p', 's', 'z', 'j', 'u']:
    for reg in ('it', 'eu'):
        for per in range(6):
            fig = plt.figure(figsize=(4.2, 4.9 if reg == 'it' else 5.0))
            ax = fig.add_axes([0.01, 0.14, 0.98, 0.84])
            M.panel(ax, kind, per, reg)
            ax.set_title('')
            M.colorbar(fig, kind, [0.06, 0.075, 0.88, 0.022])
            for t in fig.axes[-1].get_xticklabels(): t.set_fontsize(4.6)
            fig.axes[-1].xaxis.label.set_fontsize(4.6)
            p = f'{out}{kind}_{reg}_{per}.png'
            fig.savefig(p, dpi=240); plt.close(fig)
            Image.open(p).convert('RGB').save(p[:-4] + '.jpg', quality=78, optimize=True); os.remove(p)
    print(kind)
