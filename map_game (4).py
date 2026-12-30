"""
MAP  -  graph colouring by backtracking
Based on the puzzle "Map" by Simon Tatham.

Run:   python map_game.py          (Python 3.8+, nothing to install)
The game opens in your browser. Python makes and solves every puzzle;
the page at the bottom of this file only draws it and replays the steps.
"""
import json
import random
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer

PORT = 8000
COLOURS = [0, 1, 2, 3]
SIZES = {"8": (10, 8), "12": (12, 9), "20": (15, 11), "30": (20, 15)}   # regions: (width, height)


def beside(x, y, W, H):
    """The squares above, below, left and right of (x, y)."""
    near = [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]
    return [(a, b) for a, b in near if 0 <= a < W and 0 <= b < H]


# ---------- 1. GRAPH ----------
# Vertex = region.   Edge = two regions that share a border.
def build_graph(grid, W, H, n):
    graph = {v: set() for v in range(n)}
    for y in range(H):
        for x in range(W):
            for a, b in beside(x, y, W, H):
                if grid[y][x] != grid[b][a]:
                    graph[grid[y][x]].add(grid[b][a])
    return graph


# ---------- 2. BACKTRACKING ----------
def solve(graph, clues, limit=1, order=list):
    """Colour the graph. limit=2 checks for a second solution."""
    colour = list(clues)                            # None = blank
    solutions, steps = [], []

    def options(v):
        """Colours that no neighbour of v is using."""
        return [c for c in COLOURS if all(colour[u] != c for u in graph[v])]

    def backtrack():
        blank = [v for v in graph if colour[v] is None]     # list the blank regions       O(n)
        if not blank:                                       # none left: map is solved     O(1)
            solutions.append(colour[:])                     # save the answer              O(n)
            return len(solutions) == limit                  # stop when we have enough     O(1)
        v = min(blank, key=lambda v: len(options(v)))       # region with fewest options   O(n)
        for c in order(options(v)):                         # try each allowed colour      at most 3 times
            colour[v] = c                                   # CHOOSE: colour the region    O(1)
            steps.append((v, c))                            # record it for the demo       O(1)
            if backtrack():                                 # EXPLORE: solve the rest
                return True                                 # it worked, so stop           O(1)
            colour[v] = None                                # UNDO: remove the colour      O(1)
            steps.append((v, None))                         # record it for the demo       O(1)
        return False                                        # no colour works: go back     O(1)

    backtrack()
    return solutions, steps


# ---------- 3. COMPLEXITY ----------
# n = regions, u = blank regions, m = borders (m <= 3n - 6, the map is planar)
# Time:  O(3^u * n)   the region picked touches a coloured one: at most 3 options
# Space: O(n + m) = O(n)


# ---------- PUZZLE GENERATOR ----------
def make_map(W, H, n, rand):
    """Start with n single squares and grow them until the grid is full."""
    squares = [(x, y) for y in range(H) for x in range(W)]
    grid = [[None] * W for _ in range(H)]
    for v, (x, y) in enumerate(rand.sample(squares, n)):
        grid[y][x] = v
    blank = [(x, y) for x, y in squares if grid[y][x] is None]
    while blank:
        x, y = rand.choice(blank)
        a, b = rand.choice(beside(x, y, W, H))
        if grid[b][a] is not None:
            grid[y][x] = grid[b][a]
            blank.remove((x, y))
    return grid


def make_puzzle(n, seed):
    """Try 20 maps and keep the one that needs the fewest clues."""
    rand = random.Random(seed)
    W, H = SIZES[str(n)]
    puzzles = []
    while len(puzzles) < 20:
        grid = make_map(W, H, n, rand)
        graph = build_graph(grid, W, H, n)
        solutions, _ = solve(graph, [None] * n, order=lambda c: rand.sample(c, len(c)))
        if not solutions or len(set(solutions[0])) < 4:
            continue
        clues = solutions[0][:]
        for v in rand.sample(range(n), n):          # remove clues one by one
            saved, clues[v] = clues[v], None
            if saved not in clues or len(solve(graph, clues, limit=2)[0]) != 1:
                clues[v] = saved                    # this clue is needed
        puzzles.append((n - clues.count(None), grid, graph, clues))
    _, grid, graph, clues = min(puzzles, key=lambda p: p[0])
    return {"grid": grid, "graph": [sorted(graph[v]) for v in graph],
            "clues": clues, "steps": solve(graph, clues)[1]}


# ---------- 4. LOCAL DEMO ----------
PAGE = r"""<!DOCTYPE html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Map</title>
<style>
body{margin:0;padding:18px;background:#e6e6e6;color:#111;font:16px/1.45 "Segoe UI",system-ui,sans-serif}
h1{font-size:22px;margin:0 0 10px}h2{font-size:16px;margin:0 0 6px}
button,select{font:inherit;padding:5px 12px;margin:0 4px 8px 0}
main{display:flex;flex-wrap:wrap;gap:28px;margin-top:6px}main>div{flex:1 1 320px;max-width:600px}
canvas{display:block;width:100%;touch-action:none}p{margin:8px 0}#msg{font-weight:600;min-height:24px}
</style>
<h1>Map</h1>
<div>
<select id="size" aria-label="Regions"><option value="8">8 regions</option><option value="12" selected>12 regions</option><option value="20">20 regions</option><option value="30">30 regions</option></select>
<button id="new">New game</button><button id="restart">Restart</button><button id="undo">Undo</button>
<button id="solve">Solve</button><button id="step">Step</button>
<label>Speed <input id="speed" type="range" min="0" max="8" value="1"></label>
</div>
<main>
<div><h2>Map</h2><canvas id="map"></canvas><p id="msg" role="status"></p>
<p>Drag a colour from one region to another. Drag from a blank region to erase. Right-drag adds a pencil dot.</p></div>
<div><h2>Graph</h2><canvas id="graph"></canvas>
<p>Dot = region. Line = shared border. A thick ring marks a clue.</p></div>
</main>
<script>
const NAMES=['yellow','green','red','blue'],$=id=>document.getElementById(id),PAINT=['#d9a441','#6fae8d','#c9705a','#7f97cc'],S=40;
let P,W,H,colour,dots,spot,past=[],steps=null,at=0,undos=0,timer=0,active=-1,drag=null;
const region=(x,y)=>P.grid[y]?.[x]??-1,clash=(u,v)=>colour[u]!==null&&colour[u]===colour[v];

function setup(id){const c=$(id),d=devicePixelRatio||1;c.width=W*S*d;c.height=H*S*d;const g=c.getContext('2d');g.scale(d,d);return g}
function line(g,x1,y1,x2,y2,style,w){g.strokeStyle=style;g.lineWidth=w;g.beginPath();g.moveTo(x1,y1);g.lineTo(x2,y2);g.stroke()}
function disc(g,x,y,r,fill,edge,w){g.beginPath();g.arc(x,y,r,0,7);g.fillStyle=fill;g.fill();if(w){g.strokeStyle=edge;g.lineWidth=w;g.stroke()}}
function draw(){
  let g=setup('map');g.lineCap='square';
  const fill=v=>colour[v]===null?'#fff':PAINT[colour[v]];
  for(let y=0;y<H;y++)for(let x=0;x<W;x++){g.fillStyle=fill(region(x,y));g.fillRect(x*S,y*S,S+1,S+1)}
  for(const bad of [false,true])for(let y=0;y<H;y++)for(let x=0;x<W;x++){const v=region(x,y);
    for(const [a,b,...l] of [[x+1,y,x+1,y,x+1,y+1],[x,y+1,x,y+1,x+1,y+1]]){const u=region(a,b);
      if(u>=0&&u!==v&&clash(u,v)===bad)line(g,...l.map(k=>k*S),bad?'#d00000':'#111',bad?6:2.5)}}
  g.strokeStyle='#111';g.lineWidth=5;g.strokeRect(0,0,W*S,H*S);
  spot.forEach(([x,y],v)=>{
    if(v===active)disc(g,x,y,12,fill(v),'#d00000',5);
    if(colour[v]===null)[...dots[v]].forEach((c,i)=>disc(g,x-12+i*8,y,3.5,PAINT[c],'#111',1))});
  if(drag?.to)disc(g,...drag.to,drag.right?7:13,colour[drag.from]==null?'#fff':PAINT[colour[drag.from]],'#111',2);
  g=setup('graph');
  P.graph.forEach((ns,v)=>ns.forEach(u=>{if(u>v)line(g,...spot[v],...spot[u],clash(u,v)?'#d00000':'#555',clash(u,v)?5:1.8)}));
  spot.forEach(([x,y],v)=>{disc(g,x,y,16,fill(v),v===active?'#d00000':'#111',v===active?5:P.clues[v]!==null?4:1.5)});
}
const say=s=>$('msg').textContent=s;
function restart(){pause();steps=drag=null;at=undos=0;active=-1;past=[];colour=[...P.clues];dots=colour.map(()=>new Set());say('');draw()}
async function newGame(seed){pause();say('Making a puzzle...');
  try{P=await(await fetch(`/puzzle?${$('size').value}&${seed}`)).json()}catch{return say('No answer from Python. Is map_game.py still running?')}
  H=P.grid.length;W=P.grid[0].length;
  spot=P.graph.map((_,v)=>{const q=[];P.grid.forEach((r,y)=>r.forEach((k,x)=>k===v&&q.push([x,y])));   // square nearest the middle
    const m=i=>q.reduce((s,p)=>s+p[i],0)/q.length,mx=m(0),my=m(1),d=p=>Math.hypot(p[0]-mx,p[1]-my);
    return q.sort((a,b)=>d(a)-d(b))[0].map(k=>(k+.5)*S)});
  restart()}

// replay the steps that Python's backtracking took
function advance(){
  if(!steps){restart();steps=P.steps}
  if(at>=steps.length)return;
  const [v,c]=steps[at++];colour[v]=c;active=v;if(c===null)undos++;
  say(c===null?'No colour works next: backtrack':`Try ${NAMES[c]}`);
  if(at===steps.length){active=-1;say(`Solved: ${at-undos} colours tried, ${undos} backtracks.`)}
}
function pause(){clearTimeout(timer);timer=0;$('solve').textContent='Solve'}
function play(){advance();draw();if(at<steps.length)timer=setTimeout(play,1200/2**$('speed').value);else pause()}
$('solve').onclick=()=>{if(!P)return;if(timer)return pause();if(steps&&at>=steps.length)restart();$('solve').textContent='Pause';play()};
$('step').onclick=()=>{if(!P)return;pause();advance();draw()};
$('restart').onclick=()=>P&&restart();
$('undo').onclick=()=>{if(steps||!past.length)return;[colour,dots]=past.pop();say('');draw()};
$('new').onclick=$('size').onchange=()=>newGame(Math.floor(Math.random()*1e6));

// drag a colour from region to region, as in the original
const point=e=>{const b=$('map').getBoundingClientRect();return[(e.clientX-b.left)*W*S/b.width,(e.clientY-b.top)*H*S/b.height]};
const under=([x,y])=>region(Math.floor(x/S),Math.floor(y/S));
$('map').onpointerdown=e=>{if(!P)return;if(steps)return say('Press Restart to play yourself.');
  e.preventDefault();$('map').setPointerCapture(e.pointerId);drag={from:under(point(e)),right:e.button===2,to:point(e)};draw()};
$('map').onpointermove=e=>{if(drag){drag.to=point(e);draw()}};
$('map').onpointercancel=()=>{drag=null;draw()};
$('map').onpointerup=e=>{if(!drag)return;const {from,right}=drag,to=under(point(e)),c=colour[from]??null;drag=null;
  if(to>=0&&to!==from){
    if(P.clues[to]!==null)say('That region is a clue and cannot change.');
    else{past.push([[...colour],dots.map(d=>new Set(d))]);
      if(!right)colour[to]=c;else if(c!==null&&!dots[to].delete(c))dots[to].add(c);
      say(colour.every(k=>k!==null)&&!P.graph.some((ns,v)=>ns.some(u=>clash(u,v)))?'Solved!':'')}}
  draw()};
$('map').oncontextmenu=e=>e.preventDefault();
newGame(28);
</script></html>"""


class Demo(BaseHTTPRequestHandler):
    def do_GET(self):
        path, _, query = self.path.partition("?")
        n, _, seed = query.partition("&")
        if path == "/":
            self.reply("text/html; charset=utf-8", PAGE)
        elif path == "/puzzle" and n in SIZES:
            self.reply("application/json", json.dumps(make_puzzle(int(n), seed)))
        else:
            self.send_error(404)

    def reply(self, kind, text):
        body = text.encode()
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    HTTPServer.allow_reuse_address = False
    for port in range(PORT, PORT + 10):             # if 8000 is busy, try the next one
        try:
            server = HTTPServer(("127.0.0.1", port), Demo)
            break
        except OSError:
            continue
    else:
        raise SystemExit("Ports 8000 to 8009 are all busy. Close other servers and try again.")
    print(f"Map is running at http://localhost:{port}  (Ctrl+C to stop)")
    webbrowser.open(f"http://localhost:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("Stopped.")
