const fs = require('fs');
const src = fs.readFileSync(__dirname + '/data.js', 'utf8') + '\n' + fs.readFileSync(__dirname + '/engine.js', 'utf8') + '\n' +
  fs.readFileSync(__dirname + '/human.js', 'utf8').replace(/if \(typeof module[\s\S]*$/, '') +
  '\nmodule.exports={Game,legalActions,applyAction,DATA,CARDS,LANDS,NEK,isLand,RNG};';
const m = { exports: {} }; new Function('module', src)(m);
module.exports = m.exports;
