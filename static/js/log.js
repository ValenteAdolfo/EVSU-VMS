var sel = document.getElementById('date-select');
if (sel) sel.addEventListener('change', function () { document.getElementById('date-filter').submit(); });
document.querySelectorAll('form.js-confirm').forEach(function (f) {
  f.addEventListener('submit', function (e) { if (!confirm(f.dataset.confirm)) e.preventDefault(); });
});
