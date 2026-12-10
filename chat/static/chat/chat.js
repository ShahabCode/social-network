/* چت real-time: WebSocket + حباب پیام + reconnect خودکار */
(function () {
    'use strict';

    var messagesEl = document.getElementById('chat-messages');
    var form = document.getElementById('chat-form');
    var input = document.getElementById('chat-input');
    var sendBtn = document.getElementById('chat-send');
    var dot = document.getElementById('chat-status');
    var statusText = document.getElementById('chat-status-text');
    if (!messagesEl || !form) return;

    // داده‌ها با json_script از قالب میان (نه با رشته‌ی خام توی JS)
    var username = JSON.parse(document.getElementById('chat-username').textContent);
    var myId = JSON.parse(document.getElementById('chat-my-id').textContent);
    var initial = JSON.parse(document.getElementById('chat-history').textContent);

    var readUrl = messagesEl.dataset.readUrl;

    function getCookie(name) {
        var m = document.cookie.match('(?:^|; )' + name + '=([^;]*)');
        return m ? decodeURIComponent(m[1]) : '';
    }

    // پیام تازه‌ی طرف مقابل وقتی صفحه بازه: خوانده‌شده حسابش کن تا badge الکی نمونه
    function markRead() {
        if (!readUrl) return;
        fetch(readUrl, {
            method: 'POST',
            headers: { 'X-CSRFToken': getCookie('csrftoken') },
            credentials: 'same-origin'
        }).catch(function () {});
    }

    var socket = null;
    var attempts = 0;
    var MAX_ATTEMPTS = 8;

    function setStatus(state, text) {
        dot.className = 'status-dot ' + state;
        statusText.textContent = text;
        var online = state === 'online';
        input.disabled = !online;
        sendBtn.disabled = !online;
    }

    function formatTime(iso) {
        var d = new Date(iso);
        if (isNaN(d.getTime())) return '';
        return d.toLocaleTimeString('fa-IR', { hour: '2-digit', minute: '2-digit' });
    }

    function nearBottom() {
        return messagesEl.scrollHeight - messagesEl.scrollTop - messagesEl.clientHeight < 80;
    }

    function scrollBottom() {
        messagesEl.scrollTop = messagesEl.scrollHeight;
    }

    function showEmpty() {
        var el = document.createElement('div');
        el.id = 'chat-empty';
        el.className = 'chat-empty';
        el.textContent = 'هنوز پیامی نیست. اولین پیام را بفرستید 👋';
        messagesEl.appendChild(el);
    }

    function addMessage(msg) {
        var empty = document.getElementById('chat-empty');
        if (empty) empty.remove();

        var mine = Number(msg.sender_id) === Number(myId);
        var stick = mine || nearBottom();

        var row = document.createElement('div');
        row.className = 'msg ' + (mine ? 'mine' : 'other');

        var bubble = document.createElement('div');
        bubble.className = 'bubble';

        // textContent به جای innerHTML: جلوگیری از XSS
        var text = document.createElement('div');
        text.className = 'bubble-text';
        text.textContent = msg.message;

        var time = document.createElement('div');
        time.className = 'bubble-time';
        time.textContent = formatTime(msg.created);

        bubble.appendChild(text);
        bubble.appendChild(time);
        row.appendChild(bubble);
        messagesEl.appendChild(row);

        if (stick) scrollBottom();
    }

    function connect() {
        var scheme = location.protocol === 'https:' ? 'wss' : 'ws';
        setStatus('connecting', 'در حال اتصال...');
        socket = new WebSocket(scheme + '://' + location.host + '/ws/chat/' + encodeURIComponent(username) + '/');

        socket.onopen = function () {
            attempts = 0;
            setStatus('online', 'متصل');
            input.focus();
        };

        socket.onmessage = function (e) {
            try {
                var msg = JSON.parse(e.data);
                addMessage(msg);
                if (Number(msg.sender_id) !== Number(myId)) markRead();
            } catch (err) { /* پیام نامعتبر نادیده گرفته میشه */ }
        };

        socket.onclose = function () {
            if (attempts >= MAX_ATTEMPTS) {
                setStatus('offline', 'اتصال برقرار نشد. صفحه را رفرش کنید.');
                return;
            }
            var delay = Math.min(1000 * Math.pow(2, attempts), 10000);
            attempts += 1;
            setStatus('offline', 'اتصال قطع شد؛ تلاش مجدد...');
            setTimeout(connect, delay);
        };
    }

    form.addEventListener('submit', function (e) {
        e.preventDefault();
        var text = input.value.trim();
        if (!text || !socket || socket.readyState !== WebSocket.OPEN) return;
        socket.send(JSON.stringify({ message: text }));
        input.value = '';
    });

    // تاریخچه (اگه ویو بفرسته): لیستی از {message, sender_id, created} از قدیمی به جدید
    if (Array.isArray(initial) && initial.length) {
        initial.forEach(addMessage);
        scrollBottom();
    } else {
        showEmpty();
    }

    connect();
})();
