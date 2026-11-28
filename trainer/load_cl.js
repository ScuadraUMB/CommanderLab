// Node loader for the shared-engine trainer code (tests only).
const fs = require('fs');
const src = ['core.js', 'yawgmoth.js', 'cl_decks.js', 'cl_human.js'].map((f) => fs.readFileSync(__dirname + '/' + f, 'utf8').replace(/if \(typeof module[^\n]*\n?/g, '')).join('\n') +
  '\nmodule.exports = { CL, CL_DECKS, CLH };';
const m = { exports: {} }; new Function('module', src)(m);
module.exports = m.exports;
