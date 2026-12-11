/* Generuje atrapę odpowiedzi Bitget (dane losowe) do testu strony. node make_mock.js 4 > mock.json */
'use strict';
const { synthetic } = require('./backtest.js');
const hours = +process.argv[2] || 4, ms = hours * 3600e3;
const c = synthetic(1000, 11, 0.012 * Math.sqrt(hours / 4), ms);
const shift = Math.floor(Date.now() / ms) * ms - c[c.length - 1].t;
const data = c.map(x => [String(x.t + shift), String(x.o), String(x.h), String(x.l), String(x.c), String(x.v), String(x.v * x.c)]);
process.stdout.write(JSON.stringify({ code: '00000', msg: 'success', data }));
