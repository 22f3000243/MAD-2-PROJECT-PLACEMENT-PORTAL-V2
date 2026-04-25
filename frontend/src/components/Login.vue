<script setup>
import { reactive, ref } from 'vue'
import axios from 'axios'

const mode = ref('login')
const loginForm = reactive({
  email: '',
  password: ''
})

const registerForm = reactive({
  name: '',
  email: '',
  password: '',
  role: 'student',
  company_name: ''
})

const loading = ref(false)
const error = ref('')
const success = ref('')

function resetMessages() {
  error.value = ''
  success.value = ''
}

function switchMode(nextMode) {
  mode.value = nextMode
  resetMessages()
}

async function login() {
  resetMessages()
  loading.value = true

  try {
    const response = await axios.post('/auth/login', {
      email: loginForm.email,
      password: loginForm.password
    })

    const token = response.data?.access_token
    const userRole = response.data?.role

    if (!token || !userRole) {
      error.value = 'Invalid login response from server'
      return
    }

    localStorage.setItem('token', token)
    localStorage.setItem('role', userRole)

    window.location.href = '/dashboard'
  } catch (err) {
    error.value = err.response?.data?.message || 'Invalid login'
  } finally {
    loading.value = false
  }
}

async function register() {
  resetMessages()
  loading.value = true

  try {
    const payload = {
      name: registerForm.name,
      email: registerForm.email,
      password: registerForm.password,
      role: registerForm.role
    }

    if (registerForm.role === 'company') {
      payload.company_name = registerForm.company_name
    }

    const response = await axios.post('/auth/register', payload)
    const companyStatus = response.data?.data?.company_status

    success.value = registerForm.role === 'company'
      ? `Company registration submitted. Current status: ${companyStatus || 'pending'}. Login is enabled only after admin approval.`
      : 'Student registration successful. You can login now.'

    registerForm.name = ''
    registerForm.email = ''
    registerForm.password = ''
    registerForm.role = 'student'
    registerForm.company_name = ''
    mode.value = 'login'
  } catch (err) {
    error.value = err.response?.data?.message || 'Registration failed'
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="container py-5">
    <div class="row justify-content-center">
      <div class="col-12 col-md-8 col-lg-5">
        <div class="card shadow-sm border-0">
          <div class="card-body p-4">
            <h1 class="h4 text-center mb-3">Placement Portal</h1>

            <div class="d-flex gap-2 mb-3">
              <button
                type="button"
                class="btn btn-sm"
                :class="mode === 'login' ? 'btn-primary' : 'btn-outline-primary'"
                @click="switchMode('login')"
              >
                Login
              </button>
              <button
                type="button"
                class="btn btn-sm"
                :class="mode === 'register' ? 'btn-primary' : 'btn-outline-primary'"
                @click="switchMode('register')"
              >
                Register
              </button>
            </div>

            <div v-if="error" class="alert alert-danger py-2" role="alert">
              {{ error }}
            </div>

            <div v-if="success" class="alert alert-success py-2" role="alert">
              {{ success }}
            </div>

            <form v-if="mode === 'login'" @submit.prevent="login">
              <div class="mb-3">
                <label class="form-label">Email</label>
                <input v-model.trim="loginForm.email" type="email" class="form-control" required>
              </div>

              <div class="mb-3">
                <label class="form-label">Password</label>
                <input v-model="loginForm.password" type="password" class="form-control" required>
              </div>

              <button type="submit" class="btn btn-primary w-100" :disabled="loading">
                <span v-if="loading" class="spinner-border spinner-border-sm me-2" aria-hidden="true"></span>
                {{ loading ? 'Logging in...' : 'Login' }}
              </button>
            </form>

            <form v-else @submit.prevent="register">
              <div class="mb-3">
                <label class="form-label">Full Name</label>
                <input v-model.trim="registerForm.name" type="text" class="form-control" required>
              </div>

              <div class="mb-3">
                <label class="form-label">Email</label>
                <input v-model.trim="registerForm.email" type="email" class="form-control" required>
              </div>

              <div class="mb-3">
                <label class="form-label">Password</label>
                <input v-model="registerForm.password" type="password" class="form-control" required>
              </div>

              <div class="mb-3">
                <label class="form-label">Register As</label>
                <select v-model="registerForm.role" class="form-select" required>
                  <option value="student">Student</option>
                  <option value="company">Company</option>
                </select>
              </div>

              <div v-if="registerForm.role === 'company'" class="mb-3">
                <label class="form-label">Company Name</label>
                <input v-model.trim="registerForm.company_name" type="text" class="form-control" required>
              </div>

              <button type="submit" class="btn btn-primary w-100" :disabled="loading">
                <span v-if="loading" class="spinner-border spinner-border-sm me-2" aria-hidden="true"></span>
                {{ loading ? 'Registering...' : 'Create Account' }}
              </button>
            </form>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>
