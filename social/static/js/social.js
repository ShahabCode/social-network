/* Social Network - JS عمومی (بدون jQuery) */
(function () {
    'use strict';

    function csrfToken() {
        var meta = document.querySelector('meta[name="csrf-token"]');
        return meta ? meta.content : '';
    }

    window.Social = {
        // ارسال POST با CSRF و گرفتن JSON
        post: function (url, data) {
            return fetch(url, {
                method: 'POST',
                credentials: 'same-origin',
                headers: {
                    'X-CSRFToken': csrfToken(),
                    'X-Requested-With': 'XMLHttpRequest',
                    'Content-Type': 'application/x-www-form-urlencoded'
                },
                body: new URLSearchParams(data || {})
            }).then(function (response) {
                // کاربر لاگین نیست: ویو login_required به صفحه ورود ریدایرکت می‌کنه
                if (response.redirected) {
                    window.location.href = response.url;
                    return Promise.reject(new Error('redirected'));
                }
                if (!response.ok) {
                    return Promise.reject(new Error('HTTP ' + response.status));
                }
                return response.json();
            });
        },

        // پیام کوچک پایین صفحه
        toast: function (message, type) {
            var box = document.getElementById('toastBox');
            if (!box) return;
            var el = document.createElement('div');
            el.className = 'toast align-items-center border-0 text-bg-' + (type || 'dark');
            el.setAttribute('role', 'alert');
            el.innerHTML =
                '<div class="d-flex">' +
                '<div class="toast-body"></div>' +
                '<button type="button" class="btn-close btn-close-white m-auto ms-2" data-bs-dismiss="toast" aria-label="بستن"></button>' +
                '</div>';
            el.querySelector('.toast-body').textContent = message;
            box.appendChild(el);
            el.addEventListener('hidden.bs.toast', function () { el.remove(); });
            new bootstrap.Toast(el, { delay: 3000 }).show();
        }
    };

    // بستن خودکار آلرت‌ها بعد از ۵ ثانیه
    document.querySelectorAll('.alert[data-autohide]').forEach(function (alertEl) {
        setTimeout(function () {
            bootstrap.Alert.getOrCreateInstance(alertEl).close();
        }, 5000);
    });
})();
