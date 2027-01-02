/* The weekly email sign-up. Put <div data-signup></div> where it should appear and load this file.
   FORM is the number of the form in Kit (kit.com). Until it is filled in, nothing is shown. */
(function () {
  var FORM = '';
  if (!FORM) return;
  var css = document.createElement('style');
  css.textContent = '.signup{display:flex;flex-wrap:wrap;align-items:center;gap:8px 12px;margin:16px 0;font-size:16px}' +
    '.signup label{flex:0 1 auto}.signup input,.signup button{font:inherit;padding:8px 12px;border-radius:6px;box-sizing:border-box;min-height:44px}' +
    '.signup input{flex:1 1 200px;max-width:280px;min-width:0;color:inherit;background:transparent;border:1px solid #858c97}' +
    '.signup button{cursor:pointer;color:#fff;background:#1f3a5f;border:1px solid #858c97}' +
    '.signup small{flex-basis:100%;font-size:13px;opacity:.75}';
  document.head.appendChild(css);
  document.querySelectorAll('[data-signup]').forEach(function (box, i) {
    var id = 'signup-' + i;
    box.innerHTML = '<form class="signup" method="post" action="https://app.kit.com/forms/' + FORM + '/subscriptions">' +
      '<label for="' + id + '">Get the good and the bad by email every Sunday.</label>' +
      '<input id="' + id + '" type="email" name="email_address" placeholder="you@example.com" autocomplete="email" required>' +
      '<button type="submit">Sign up</button><small>One email a week from Mike Carey. Unsubscribe any time.</small></form>';
  });
})();
