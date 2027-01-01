// Sure Thing heat map: one light outline of every low-to-moderate income tract, for the zoomed-out national map.
// Usage: node heatmap_income_shape.js <site/data/map>    (after heatmap_income.py; needs npm i topojson-client topojson-server topojson-simplify)
const fs = require('fs'), path = require('path'), root = process.argv[2], load = p => JSON.parse(fs.readFileSync(path.join(root, p)));
const need = n => require(require.resolve(n, { paths: [process.cwd()] }));
const { merge } = need('topojson-client'), { topology } = need('topojson-server'), { presimplify, simplify, filter, filterWeight } = need('topojson-simplify');
const area = r => { let s = 0; for (let i = 0, j = r.length - 1; i < r.length; j = i++) s += (r[j][0] + r[i][0]) * (r[j][1] - r[i][1]); return Math.abs(s / 2); };
const feats = fs.readdirSync(path.join(root, 'geo/tract')).sort().map(f => {
  const t = load('geo/tract/' + f), st = f.slice(0, 2), inc = load('income/' + st + '.json'), yes = new Set(inc.ids.filter((id, i) => inc.pct[i] != null && inc.pct[i] < 80));
  const o = Object.values(t.objects)[0], g = merge(t, o.geometries.filter(x => yes.has(x.id)));
  g.coordinates = g.coordinates.map(p => [p[0], ...p.slice(1).filter(h => area(h) > 4e6)]).filter(p => area(p[0]) > 4e5);      // square meters
  return { type: 'Feature', id: st, properties: {}, geometry: g };
});
let t = simplify(presimplify(topology({ lmi: { type: 'FeatureCollection', features: feats } })), 7e5);
t = topology({ lmi: need('topojson-client').feature(t, t.objects.lmi) }, 2e4);
fs.writeFileSync(path.join(root, 'geo/lmi.json'), JSON.stringify(t)); console.log('geo/lmi.json', (fs.statSync(path.join(root, 'geo/lmi.json')).size / 1024).toFixed(0) + ' KB', feats.length, 'states');
