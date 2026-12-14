document.getElementById('pw-eye').addEventListener('click', function () {
  var inp = document.getElementById('id_password');
  var icon = document.getElementById('pw-eye-icon');
  var hidden = inp.type === 'password';
  inp.type = hidden ? 'text' : 'password';
  icon.className = hidden ? 'ti ti-eye-off' : 'ti ti-eye';
  inp.focus();
});
