const TOKEN_KEY = 'fontsmartcards_token'
const EMAIL_KEY = 'fontsmartcards_email'

export function getToken() {
  return sessionStorage.getItem(TOKEN_KEY)
}

export function getEmail() {
  return sessionStorage.getItem(EMAIL_KEY) || ''
}

export function saveSession(token, email) {
  sessionStorage.setItem(TOKEN_KEY, token)
  sessionStorage.setItem(EMAIL_KEY, email)
}

export function clearSession() {
  sessionStorage.removeItem(TOKEN_KEY)
  sessionStorage.removeItem(EMAIL_KEY)
}
