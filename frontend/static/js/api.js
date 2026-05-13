const API = "http://127.0.0.1:8000";

// --- Storage ||||||||||||||-
const getToken   = ()  => localStorage.getItem("ag_token");
const setToken   = (t) => localStorage.setItem("ag_token", t);
const getUser    = ()  => JSON.parse(localStorage.getItem("ag_user") || "null");
const setUser    = (u) => localStorage.setItem("ag_user", JSON.stringify(u));
const clearAuth  = ()  => { localStorage.removeItem("ag_token"); localStorage.removeItem("ag_user"); };
const isLoggedIn = () => !!getToken();

const authHeaders = () => ({ "Authorization": `Bearer ${getToken()}` });
const jsonHeaders = () => ({ "Content-Type": "application/json", "Authorization": `Bearer ${getToken()}` });

// --- Auth ||||||||||||||----
async function apiRegister(data) {
  const r = await fetch(`${API}/auth/register`, {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data)
  });
  return [r.status, await r.json()];
}

async function apiLogin(email, password) {
  const r = await fetch(`${API}/auth/login`, {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password })
  });
  return [r.status, await r.json()];
}

async function apiMe() {
  const r = await fetch(`${API}/auth/me`, { headers: authHeaders() });
  return [r.status, await r.json()];
}

async function apiUpdateProfile(data) {
  const r = await fetch(`${API}/auth/me`, {
    method: "PATCH", headers: jsonHeaders(), body: JSON.stringify(data)
  });
  return [r.status, await r.json()];
}

async function apiSearchUsers(q) {
  const r = await fetch(`${API}/auth/search?q=${encodeURIComponent(q)}`, { headers: authHeaders() });
  return [r.status, await r.json()];
}

async function apiGetProfile(username) {
  const r = await fetch(`${API}/auth/users/${username}`, { headers: authHeaders() });
  return [r.status, await r.json()];
}

// --- Friends ||||||||||||||-
async function apiGetFriends() {
  const r = await fetch(`${API}/friends/`, { headers: authHeaders() });
  return [r.status, await r.json()];
}

async function apiGetReceivedRequests() {
  const r = await fetch(`${API}/friends/requests/received`, { headers: authHeaders() });
  return [r.status, await r.json()];
}

async function apiSendFriendRequest(username) {
  const r = await fetch(`${API}/friends/request/${username}`, {
    method: "POST", headers: authHeaders()
  });
  return [r.status, await r.json()];
}

async function apiAcceptRequest(requestId) {
  const r = await fetch(`${API}/friends/accept/${requestId}`, {
    method: "POST", headers: authHeaders()
  });
  return [r.status, await r.json()];
}

async function apiRejectRequest(requestId) {
  const r = await fetch(`${API}/friends/reject/${requestId}`, {
    method: "POST", headers: authHeaders()
  });
  return [r.status, await r.json()];
}

async function apiUnfriend(username) {
  const r = await fetch(`${API}/friends/unfriend/${username}`, {
    method: "DELETE", headers: authHeaders()
  });
  return r.status;
}

async function apiFriendSuggestions() {
  const r = await fetch(`${API}/friends/suggestions`, { headers: authHeaders() });
  return [r.status, await r.json()];
}

// --- Posts ||||||||||||||---
async function apiCreatePost(body, privacy, image_url, group_id) {
  const payload = { body, privacy };
  if (image_url) payload.image_url = image_url;
  if (group_id)  payload.group_id  = group_id;
  const r = await fetch(`${API}/posts/`, {
    method: "POST", headers: jsonHeaders(), body: JSON.stringify(payload)
  });
  return [r.status, await r.json()];
}

async function apiGetHomeFeed(skip = 0) {
  const r = await fetch(`${API}/posts/feed/home?skip=${skip}`, { headers: authHeaders() });
  return [r.status, await r.json()];
}

async function apiGetUserPosts(username) {
  const r = await fetch(`${API}/posts/user/${username}`, { headers: authHeaders() });
  return [r.status, await r.json()];
}

async function apiDeletePost(id) {
  const r = await fetch(`${API}/posts/${id}`, { method: "DELETE", headers: authHeaders() });
  return r.status;
}

async function apiLikePost(id) {
  const r = await fetch(`${API}/posts/${id}/like`, { method: "POST", headers: authHeaders() });
  return [r.status, await r.json()];
}

async function apiGetComments(id) {
  const r = await fetch(`${API}/posts/${id}/comments`, { headers: authHeaders() });
  return [r.status, await r.json()];
}

async function apiAddComment(id, body) {
  const r = await fetch(`${API}/posts/${id}/comments`, {
    method: "POST", headers: jsonHeaders(), body: JSON.stringify({ body })
  });
  return [r.status, await r.json()];
}

async function apiDeleteComment(id) {
  const r = await fetch(`${API}/posts/comments/${id}`, {
    method: "DELETE", headers: authHeaders()
  });
  return r.status;
}

// --- Notifications -------------------
async function apiGetNotifications() {
  const r = await fetch(`${API}/notifications/`, { headers: authHeaders() });
  return [r.status, await r.json()];
}

async function apiUnreadCount() {
  const r = await fetch(`${API}/notifications/unread`, { headers: authHeaders() });
  return [r.status, await r.json()];
}

async function apiMarkAllRead() {
  const r = await fetch(`${API}/notifications/read`, { method: "POST", headers: authHeaders() });
  return [r.status, await r.json()];
}

// --- Groups ||||||||||||||--
async function apiGetMyGroups() {
  const r = await fetch(`${API}/groups/mine`, { headers: authHeaders() });
  return [r.status, await r.json()];
}

async function apiExploreGroups() {
  const r = await fetch(`${API}/groups/explore`, { headers: authHeaders() });
  return [r.status, await r.json()];
}

async function apiGetGroup(id) {
  const r = await fetch(`${API}/groups/${id}`, { headers: authHeaders() });
  return [r.status, await r.json()];
}

async function apiCreateGroup(data) {
  const r = await fetch(`${API}/groups/`, {
    method: "POST", headers: jsonHeaders(), body: JSON.stringify(data)
  });
  return [r.status, await r.json()];
}

async function apiJoinGroup(id) {
  const r = await fetch(`${API}/groups/${id}/join`, { method: "POST", headers: authHeaders() });
  return [r.status, await r.json()];
}

async function apiLeaveGroup(id) {
  const r = await fetch(`${API}/groups/${id}/leave`, { method: "DELETE", headers: authHeaders() });
  return r.status;
}

async function apiGetGroupPosts(id) {
  const r = await fetch(`${API}/groups/${id}/posts`, { headers: authHeaders() });
  return [r.status, await r.json()];
}

// --- Events ||||||||||||||--
async function apiGetEvents() {
  const r = await fetch(`${API}/events/`, { headers: authHeaders() });
  return [r.status, await r.json()];
}

async function apiGetMyEvents() {
  const r = await fetch(`${API}/events/mine`, { headers: authHeaders() });
  return [r.status, await r.json()];
}

async function apiGetEvent(id) {
  const r = await fetch(`${API}/events/${id}`, { headers: authHeaders() });
  return [r.status, await r.json()];
}

async function apiCreateEvent(data) {
  const r = await fetch(`${API}/events/`, {
    method: "POST", headers: jsonHeaders(), body: JSON.stringify(data)
  });
  return [r.status, await r.json()];
}

async function apiRsvp(eventId, status) {
  const r = await fetch(`${API}/events/${eventId}/rsvp`, {
    method: "POST", headers: jsonHeaders(), body: JSON.stringify({ status })
  });
  return [r.status, await r.json()];
}

// --- Marketplace ---------------------
async function apiGetListings(params = {}) {
  const q = new URLSearchParams(params).toString();
  const r = await fetch(`${API}/marketplace/?${q}`, { headers: authHeaders() });
  return [r.status, await r.json()];
}

async function apiGetListing(id) {
  const r = await fetch(`${API}/marketplace/${id}`, { headers: authHeaders() });
  return [r.status, await r.json()];
}

async function apiCreateListing(data) {
  const r = await fetch(`${API}/marketplace/`, {
    method: "POST", headers: jsonHeaders(), body: JSON.stringify(data)
  });
  return [r.status, await r.json()];
}

async function apiContactSeller(id) {
  const r = await fetch(`${API}/marketplace/${id}/contact`, {
    method: "POST", headers: authHeaders()
  });
  return [r.status, await r.json()];
}

async function apiMarkSold(id) {
  const r = await fetch(`${API}/marketplace/${id}`, {
    method: "PATCH", headers: jsonHeaders(), body: JSON.stringify({ is_sold: true })
  });
  return [r.status, await r.json()];
}

// --- UI Helpers ----====
function showToast(msg, type = "") {
  let el = document.getElementById("toast");
  if (!el) { el = document.createElement("div"); el.id = "toast"; el.className = "toast"; document.body.appendChild(el); }
  el.textContent = msg;
  el.className   = `toast ${type} show`;
  setTimeout(() => el.className = `toast ${type}`, 2800);
}

function timeAgo(iso) {
  const s = (Date.now() - new Date(iso)) / 1000;
  if (s < 60)     return "just now";
  if (s < 3600)   return `${Math.floor(s / 60)}m`;
  if (s < 86400)  return `${Math.floor(s / 3600)}h`;
  if (s < 604800) return `${Math.floor(s / 86400)}d`;
  return new Date(iso).toLocaleDateString("en-ZA", { day: "numeric", month: "short" });
}

function formatDate(iso) {
  return new Date(iso).toLocaleDateString("en-ZA", {
    weekday: "short", month: "short", day: "numeric",
    hour: "2-digit", minute: "2-digit"
  });
}

function initTheme() {
  const t   = localStorage.getItem("ag_theme") || "light";
  document.documentElement.setAttribute("data-theme", t);
  const btn = document.getElementById("themeBtn");
  if (btn) btn.textContent = t === "dark" ? "☀️" : "🌙";
}

function toggleTheme() {
  const isDark = document.documentElement.getAttribute("data-theme") === "dark";
  const next   = isDark ? "light" : "dark";
  document.documentElement.setAttribute("data-theme", next);
  localStorage.setItem("ag_theme", next);
  const btn = document.getElementById("themeBtn");
  if (btn) btn.textContent = next === "dark" ? "☀️" : "🌙";
}

function avatarHTML(user, size = 40) {
  const letter = (user.display_name || user.username || "?")[0].toUpperCase();
  return `
    <div class="avatar" style="width:${size}px;height:${size}px;font-size:${Math.floor(size*0.38)}px"
         onclick="event.stopPropagation();window.location.href='profile.html?u=${user.username}'">
      ${user.avatar_url
        ? `<img src="${user.avatar_url}" onerror="this.style.display='none'"/>`
        : letter}
    </div>`;
}

function privacyIcon(privacy) {
  return privacy === "public" ? "🌐" : privacy === "friends" ? "👥" : "🔒";
}

function postCardHTML(p, showComments = false) {
  const me    = getUser();
  const isOwn = me && me.id === p.author.id;
  return `
    <div class="post-card" id="post-${p.id}">
      <div class="post-header">
        ${avatarHTML(p.author, 40)}
        <div class="post-author-info">
          <div class="post-author-name"
               onclick="window.location.href='profile.html?u=${p.author.username}'">
            ${p.author.display_name || p.author.username}
          </div>
          <div class="post-meta">
            <span>${timeAgo(p.created_at)}</span>
            <span>·</span>
            <span class="privacy-icon">${privacyIcon(p.privacy)}</span>
          </div>
        </div>
        ${isOwn ? `
          <button class="post-more-btn" onclick="deletePost(${p.id})">···</button>
        ` : ""}
      </div>
      <div class="post-body">${p.body}</div>
      ${p.image_url ? `<img class="post-image" src="${p.image_url}" alt="post image"/>` : ""}
      <div class="post-stats">
        <span id="like-count-${p.id}">
          ${p.like_count > 0 ? `👍 ${p.like_count}` : ""}
        </span>
        <span style="cursor:pointer" onclick="toggleComments(${p.id})">
          ${p.comment_count > 0 ? `${p.comment_count} comment${p.comment_count !== 1 ? "s" : ""}` : ""}
        </span>
      </div>
      <div class="post-actions">
        <button class="post-action-btn ${p.liked ? "liked" : ""}"
                id="like-btn-${p.id}"
                onclick="likePost(${p.id})">
          👍 Like
        </button>
        <button class="post-action-btn"
                onclick="toggleComments(${p.id})">
          💬 Comment
        </button>
      </div>
      <div class="comments-section" id="comments-${p.id}" style="display:none">
        <div class="comment-input-row">
          ${avatarHTML(me || {username:"?"}, 32)}
          <input class="comment-input" type="text"
                 placeholder="Write a comment..."
                 onkeydown="if(event.key==='Enter') submitComment(${p.id}, this)"/>
        </div>
        <div id="comment-list-${p.id}"></div>
      </div>
    </div>`;
}

async function likePost(id) {
  const [, data] = await apiLikePost(id);
  const btn  = document.getElementById(`like-btn-${id}`);
  const cnt  = document.getElementById(`like-count-${id}`);
  if (btn) btn.classList.toggle("liked", data.liked);
  if (cnt) cnt.textContent = data.like_count > 0 ? `👍 ${data.like_count}` : "";
}

async function deletePost(id) {
  if (!confirm("Delete this post?")) return;
  const status = await apiDeletePost(id);
  if (status === 204) {
    document.getElementById(`post-${id}`)?.remove();
    showToast("Post deleted");
  }
}

async function toggleComments(postId) {
  const section = document.getElementById(`comments-${postId}`);
  if (!section) return;
  if (section.style.display === "none") {
    section.style.display = "block";
    const [, comments] = await apiGetComments(postId);
    const list = document.getElementById(`comment-list-${postId}`);
    if (list) list.innerHTML = comments.map(c => commentHTML(c)).join("");
  } else {
    section.style.display = "none";
  }
}

async function submitComment(postId, input) {
  const body = input.value.trim();
  if (!body) return;
  const [status, data] = await apiAddComment(postId, body);
  if (status === 201) {
    input.value = "";
    const list = document.getElementById(`comment-list-${postId}`);
    if (list) list.insertAdjacentHTML("beforeend", commentHTML(data));
  }
}

function commentHTML(c) {
  const me = getUser();
  return `
    <div class="comment-row" id="comment-${c.id}">
      ${avatarHTML(c.author, 32)}
      <div>
        <div class="comment-bubble">
          <div class="comment-author-name"
               onclick="window.location.href='profile.html?u=${c.author.username}'">
            ${c.author.display_name || c.author.username}
          </div>
          <div class="comment-text">${c.body}</div>
        </div>
        <div class="comment-time">${timeAgo(c.created_at)}</div>
      </div>
      ${me && me.id === c.author.id
        ? `<button onclick="deleteComment(${c.id})"
                  style="background:none;border:none;color:var(--text-muted);
                         cursor:pointer;font-size:12px;align-self:center">
             Delete
           </button>`
        : ""}
    </div>`;
}

async function deleteComment(id) {
  const status = await apiDeleteComment(id);
  if (status === 204) document.getElementById(`comment-${id}`)?.remove();
}

function closeModal(id, e) {
  if (e.target.id === id) document.getElementById(id).style.display = "none";
}

function logout() {
  clearAuth();
  window.location.href = "login.html";
}