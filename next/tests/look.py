"""Pictures of every page, wide and narrow, light and dark, and an alignment check on each:
nothing cut off, nothing outside its box, words in the middle of their buttons."""
from drive import *
D = ROOT + "/work/tests/github_samples/Documents/"
CHECK = r"""
const bad=[],vis=e=>{const r=e.getBoundingClientRect();return r.width>0&&r.height>0&&getComputedStyle(e).visibility!='hidden'&&getComputedStyle(e).opacity!=0};
const name=e=>(e.id?'#'+e.id:e.tagName.toLowerCase()+'.'+[...e.classList].join('.'))+' "'+(e.textContent||e.value||'').trim().slice(0,28)+'"';
const scrolls=e=>{for(let p=e.parentElement;p;p=p.parentElement){const o=getComputedStyle(p);if(/auto|scroll|hidden/.test(o.overflowY+o.overflowX))return p}return null};
for(const e of document.querySelectorAll('button,.lab,h1,h2,h3,b,p,span,.box,.tip,.px,.sw,.seg,.type,.badge,.pager,label,a')){
 if(!vis(e))continue;const r=e.getBoundingClientRect(),c=e.closest('.modal,.pop,.card,.side,header');
 if(!e.closest('.cut,.fit,.kinds,.leaf,.panes,.thumbs')&&e.children.length==0&&e.scrollWidth>e.clientWidth+1&&getComputedStyle(e).overflow!='visible')bad.push('cut '+name(e));
 if(c&&!e.closest('.panes,.crop,.fill,.kinds,.sheetp')){const q=c.getBoundingClientRect();if(r.right>q.right+1||r.left<q.left-1)bad.push('outside '+name(e)+' by '+Math.round(Math.max(r.right-q.right,q.left-r.left)));
  const s=scrolls(e),z=s&&s.getBoundingClientRect();if(z&&s!=c&&(r.right>z.right+1.5)&&!e.closest('.tabs'))bad.push('past '+name(e)+' in '+name(s));}
}
for(const b of document.querySelectorAll('.btn,.chip,.go')){if(!vis(b))continue;const q=b.getBoundingClientRect();for(const c of b.children){if(c.matches('.cut'))continue;const g=document.createRange();g.selectNodeContents(c);const k=c.matches('svg')?c.getBoundingClientRect():g.getBoundingClientRect();if(k.width&&(k.right>q.right-2.5||k.left<q.left+2.5)&&!c.matches('.x,.add'))bad.push('tight '+name(b))}}
for(const o of document.querySelectorAll('.opt,.qrow,.set')){if(!vis(o))continue;const a=[...o.children].filter(vis);for(let i=1;i<a.length;i++){const g=document.createRange();g.selectNodeContents(a[i-1]);const p=g.getBoundingClientRect(),r=a[i].getBoundingClientRect();if(p.right>r.left+1&&p.left<r.left&&p.bottom>r.top+3&&p.top<r.bottom-3)bad.push('overlap '+name(a[i-1])+' / '+name(a[i]))}}
for(const b of document.querySelectorAll('.btn,.chip,.seg button,.go,.type,.nav a,.box,.status')){ if(!vis(b))continue;const q=b.getBoundingClientRect(),t=[...b.querySelectorAll('span,b')].filter(x=>vis(x)&&x.children.length==0&&x.textContent.trim()&&!x.closest('.fill'))[0]||(b.children.length?null:b);
 if(!t||!t.textContent.trim())continue;const g=document.createRange();g.selectNodeContents(t);const k=g.getBoundingClientRect();
 if(b.matches('.box'))continue;
 const st=getComputedStyle(t),cv=(window._cv=window._cv||document.createElement('canvas').getContext('2d'));cv.font=st.fontWeight+' '+st.fontSize+' '+st.fontFamily;const m=cv.measureText('H'),f=cv.measureText('x');
 const base=k.top+(k.height-(f.fontBoundingBoxAscent+f.fontBoundingBoxDescent))/2+f.fontBoundingBoxAscent,capmid=base-m.actualBoundingBoxAscent/2,off=capmid-(q.top+q.height/2);
 if(Math.abs(off)>1.6)bad.push('off-centre '+off.toFixed(1)+' '+name(b));
 if(b.matches('.btn:not(.pick),.chip:not(:has(svg)):not(:has(.dot))')&&b.children.length<2){const o=(k.left+k.right)/2-(q.left+q.right)/2;if(Math.abs(o)>1.6)bad.push('sideways '+o.toFixed(1)+' '+name(b))}}
// neighbours on one line share a middle
for(const row of document.querySelectorAll('.head,.row,.vbar,.gorow,.pager,.qsave,.qend,.vfoot,.btns,.top,.line,.g2,.g3')){if(!vis(row))continue;const ks=[...row.children].filter(vis);const m=ks.map(k=>{const r=k.getBoundingClientRect();return[(r.top+r.bottom)/2,r.top,r.bottom,k]});for(let i=1;i<m.length;i++)if(m[i][1]<m[i-1][2]&&m[i][2]>m[i-1][1]&&Math.abs(m[i][0]-m[i-1][0])>1.6&&!row.matches('.words')&&!m[i][3].matches('.tick'))bad.push('uneven '+(m[i][0]-m[i-1][0]).toFixed(1)+' '+name(m[i][3])+' beside '+name(m[i-1][3]))}
return [...new Set(bad)]"""


class Look(Drive):
    def look(self, name, shot=True):
        self.settle(120)
        bad = self.js(CHECK)
        self.ok(name, not bad, "; ".join(bad[:9]))
        if shot:
            self.shot(name)


def sheet(names, out, cols=2, width=900):
    """Several pictures on one, to look over at once."""
    from PIL import Image
    ims = [Image.open(os.path.join(OUT, n + ".png")).convert("RGB") for n in names]
    ims = [i.resize((width, round(i.height * width / i.width)), Image.LANCZOS) for i in ims]
    h = max(i.height for i in ims)
    S = Image.new("RGB", (cols * (width + 10), (len(ims) + cols - 1) // cols * (h + 10)), "#888")
    for k, i in enumerate(ims):
        S.paste(i, (k % cols * (width + 10), k // cols * (h + 10)))
    S.save(os.path.join(OUT, out + ".png"))


TOOLS = ["To PDF", "To images", "PDF to Office", "PDF to text", "Merge", "Split", "Compress", "Unzip", "Video & audio"]


def tools(tag, size, settings, empty=False):
    names = []
    with Look(size=size, settings=settings, name=tag) as d:
        for t in range(9):
            if t == 0 and not empty:
                d.add([D + "Garden planner.pdf", D + "Sunset hills.jpg", D + "Lake morning.jpg"])
            d.js("UI.links[%d].click(); return 1" % t)
            n = "%s_%d" % (tag, t)
            d.look(n)
            names.append(n)
        print(tag, "problems:", d.fails)
    return names


if __name__ == "__main__":
    which = sys.argv[1]
    if which == "wide":
        n = tools("wide", (1500, 940), {})
        sheet(n[1:9], "sheet_wide")
    elif which == "narrow":
        n = tools("narrow", (1100, 740), {"theme": "dark"})
        sheet(n[:8], "sheet_narrow")
    elif which == "empty":
        n = tools("empty", (1500, 940), {"theme": "dark"}, True)[:2] + tools("emptyn", (1180, 800), {}, True)[7:9]
        sheet(n, "sheet_empty")
    elif which == "de":
        n = tools("de", (1100, 740), {"language": "de"})[:4] + tools("dew", (1500, 940), {"language": "de"})[1:5]
        sheet(n, "sheet_de")
