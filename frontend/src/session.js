const TOKEN_KEY = 'fontsmartcards_token'
const EMAIL_KEY = 'fontsmartcards_email'
const ROLE_KEY = 'fontsmartcards_role'

export function getToken() {
  return sessionStorage.getItem(TOKEN_KEY)
}

export function getEmail() {
  return sessionStorage.getItem(EMAIL_KEY) || ''
}

export function getRole() {
  return sessionStorage.getItem(ROLE_KEY) || ''
}

export function saveSession(token, email, role = 'tenant') {
  sessionStorage.setItem(TOKEN_KEY, token)
  sessionStorage.setItem(EMAIL_KEY, email)
  sessionStorage.setItem(ROLE_KEY, role)
}

export function clearSession() {
  sessionStorage.removeItem(TOKEN_KEY)
  sessionStorage.removeItem(EMAIL_KEY)
  sessionStorage.removeItem(ROLE_KEY)
}

export function isAdmin() {
  return getRole() === 'admin' && Boolean(getToken())
}
