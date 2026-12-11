/* The browser scorer must agree with the Python one, exactly as the Python one
   agrees with scikit-learn. Run:
     python tests/make_js_parity_input.py && node tests/test_js_parity.js        */
const fs = require('fs');
const path = require('path');
const { Model, detectLanguage, prepareEnglish, prepareArabic } = require(path.join(__dirname, '..', 'docs', 'app.js'));

const input = JSON.parse(fs.readFileSync(process.env.PARITY_INPUT || '/tmp/parity_input.json', 'utf8'));
const models = {
  en: new Model(JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'models', 'model_en.json'), 'utf8'))),
  ar: new Model(JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'models', 'model_ar.json'), 'utf8'))),
};

let worst = 0, worstText = '';
for (const row of input) {
  const prepared = row.lang === 'ar' ? prepareArabic(row.text) : prepareEnglish(row.text);
  const p = models[row.lang].score(prepared).p_real;
  const diff = Math.abs(p - row.p_py);
  if (diff > worst) { worst = diff; worstText = row.text.slice(0, 60); }
}
console.log(`checked ${input.length} articles, max |p_js - p_py| = ${worst.toExponential(2)}`);
if (worst > 1e-9) {
  console.error('MISMATCH near:', worstText);
  process.exit(1);
}
console.log('OK: browser scorer matches the Python scorer');
