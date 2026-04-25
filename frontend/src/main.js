import { createApp } from 'vue'
import axios from 'axios'
import './style.css'
import 'bootstrap/dist/css/bootstrap.min.css'
import App from './App.vue'

axios.defaults.baseURL = 'http://127.0.0.1:5000'

axios.interceptors.request.use((config) => {
	const token = localStorage.getItem('token')
	if (token) {
		config.headers = config.headers || {}
		config.headers.Authorization = `Bearer ${token}`
	}
	return config
})

createApp(App).mount('#app')
