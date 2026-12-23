// Locate editor test targets in examples/proofs/squares.model.
const assert = require('node:assert/strict');

module.exports = function squarePositions(text) {
  const lines = text.split(/\r?\n/);
  function findLine(statement) {
    const line = lines.findIndex(value => value.trim() === statement);
    assert.notEqual(line, -1, `Missing "${statement}" in squares.model`);
    return line;
  }
  const declaration = findLine('- Square');
  const reference = findLine('- ?x is_a Square');
  return {
    declaration: {line: declaration, character: lines[declaration].indexOf('Square')},
    // Place the cursor inside the symbol.
    position: {line: reference, character: lines[reference].indexOf('Square') + 1},
    goal: findLine('square_is_quadrilateral:'),
  };
};
