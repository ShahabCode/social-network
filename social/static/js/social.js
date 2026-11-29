/* Social Network - JS عمومی (بدون jQuery) */
(function () {
    'use strict';

    function csrfToken() {
        var meta = document.querySelector('meta[name="csrf-token"]');
        return meta ? meta.content : '';
    }

    var FA_DIGITS = '۰۱۲۳۴۵۶۷۸۹';

    function faNum(value) {
        return String(value).replace(/\d/g, function (d) { return FA_DIGITS[d]; });
    }

    window.Social = {
        faNum: faNum,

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

    // ---------- لایک / ذخیره / فالو (هوک‌ها با data-*) ----------
    function swapIcon(btn, onClass, offClass, active) {
        var icon = btn.querySelector('i.bi');
        if (!icon) return;
        icon.classList.toggle(onClass, active);
        icon.classList.toggle(offClass, !active);
    }

    function fail(data) {
        if (data && data.error) throw new Error(data.error);
    }

    var handlers = {
        like: function (btn) {
            return Social.post(btn.dataset.url, { post_id: btn.dataset.postId }).then(function (data) {
                fail(data);
                btn.setAttribute('aria-pressed', data.liked ? 'true' : 'false');
                swapIcon(btn, 'bi-heart-fill', 'bi-heart', data.liked);
                var count = btn.querySelector('[data-like-count]');
                if (count) count.textContent = faNum(data.likes_count);
            });
        },
        save: function (btn) {
            return Social.post(btn.dataset.url, { post_id: btn.dataset.postId }).then(function (data) {
                fail(data);
                btn.setAttribute('aria-pressed', data.saved ? 'true' : 'false');
                swapIcon(btn, 'bi-bookmark-fill', 'bi-bookmark', data.saved);
                Social.toast(data.saved ? 'به ذخیره‌شده‌ها اضافه شد.' : 'از ذخیره‌شده‌ها حذف شد.');
            });
        },
        follow: function (btn) {
            return Social.post(btn.dataset.url, { id: btn.dataset.userId }).then(function (data) {
                fail(data);
                btn.classList.toggle('btn-primary', !data.follow);
                btn.classList.toggle('btn-outline-secondary', data.follow);
                var label = btn.querySelector('[data-follow-label]');
                if (label) label.textContent = data.follow ? 'لغو دنبال کردن' : 'دنبال کردن';
                var id = btn.dataset.userId;
                document.querySelectorAll('[data-followers-count="' + id + '"]').forEach(function (el) {
                    el.textContent = faNum(data.followers);
                });
                document.querySelectorAll('[data-following-count="' + id + '"]').forEach(function (el) {
                    el.textContent = faNum(data.following);
                });
            });
        }
    };

    document.addEventListener('click', function (e) {
        var btn = e.target.closest('[data-like], [data-save], [data-follow]');
        if (!btn || btn.disabled) return;
        var type = btn.hasAttribute('data-like') ? 'like' : (btn.hasAttribute('data-save') ? 'save' : 'follow');
        e.preventDefault();
        btn.disabled = true;
        handlers[type](btn)
            .catch(function (err) {
                if (err.message !== 'redirected') Social.toast('خطایی رخ داد. دوباره تلاش کنید.', 'danger');
            })
            .then(function () { btn.disabled = false; });
    });

    // بستن خودکار آلرت‌ها بعد از ۵ ثانیه
    document.querySelectorAll('.alert[data-autohide]').forEach(function (alertEl) {
        setTimeout(function () {
            bootstrap.Alert.getOrCreateInstance(alertEl).close();
        }, 5000);
    });
})();
