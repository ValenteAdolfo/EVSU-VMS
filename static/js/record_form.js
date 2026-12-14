(function () {
  var rows = document.querySelectorAll('.counter-row');
  function fmt(g) {
    if (g === 0) return '0 g';
    if (g >= 1e6) return (g / 1e6).toFixed(2) + ' t';
    if (g >= 1000) return (g / 1000).toFixed(2) + ' kg';
    return g + ' g';
  }
  function refresh() {
    var v = 0, c = 0;
    rows.forEach(function (r) {
      var n = parseInt(r.querySelector('input').value, 10) || 0;
      v += n; c += n * parseInt(r.dataset.co2, 10);
    });
    document.getElementById('msummary').textContent = v + ' vehicles · ' + fmt(c) + ' CO2';
  }
  rows.forEach(function (r) {
    var input = r.querySelector('input');
    r.querySelectorAll('.count-btn').forEach(function (b) {
      b.addEventListener('click', function () {
        input.value = Math.max(0, (parseInt(input.value, 10) || 0) + parseInt(b.dataset.delta, 10));
        refresh();
      });
    });
    input.addEventListener('input', refresh);
  });
  refresh();
})();
