<script>
import axios from 'axios'

export default {
  name: 'DashboardPage',
  data() {
    return {
      role: localStorage.getItem('role') || localStorage.getItem('userRole') || '',
      token: localStorage.getItem('token') || '',
      message: '',
      messageType: 'info',
      driveSearch: '',
      studentDrives: [],
      studentApplications: [],
      studentProfile: {
        name: '',
        resume_url: '',
        password: '',
      },
      companyForm: {
        title: '',
        description: '',
        location: '',
        deadline: '',
      },
      todayDate: new Date().toISOString().split('T')[0],
      companyDrives: [],
      editingDriveId: null,
      driveEditForm: {
        title: '',
        description: '',
        location: '',
        deadline: '',
        package_ctc: '',
        eligibility: '',
      },
      applicantsByDrive: {},
      stats: {},
      adminView: 'stats',
      applications: [],
      studentSearch: '',
      companySearch: '',
      driveAdminSearch: '',
      students: [],
      companies: [],
      drives: [],
    }
  },
  computed: {
    messageClass() {
      return `alert-${this.messageType}`
    },
  },
  methods: {
    setMessage(text, type = 'info') {
      this.message = text
      this.messageType = type
    },
    logout() {
      localStorage.removeItem('token')
      localStorage.removeItem('role')
      localStorage.removeItem('userRole')
      localStorage.removeItem('userEmail')
      window.location.href = '/'
    },
    async loadStudentDrives() {
      try {
        const res = await axios.get('/student/drives', {
          params: { q: this.driveSearch || undefined }
        })
        this.studentDrives = res.data.data || []
      } catch (err) {
        this.setMessage(err.response?.data?.message || 'Failed to load drives', 'danger')
      }
    },
    async loadStudentProfile() {
      try {
        const res = await axios.get('/student/profile')
        this.studentProfile.name = res.data.data?.name || ''
        this.studentProfile.resume_url = res.data.data?.resume_url || ''
        this.studentProfile.password = ''
      } catch (err) {
        this.setMessage(err.response?.data?.message || 'Failed to load profile', 'danger')
      }
    },
    async saveStudentProfile() {
      try {
        await axios.put('/student/profile', this.studentProfile)
        this.studentProfile.password = ''
        this.setMessage('Profile updated successfully', 'success')
      } catch (err) {
        this.setMessage(err.response?.data?.message || 'Failed to update profile', 'danger')
      }
    },
    async applyToDrive(driveId) {
      try {
        await axios.post(`/student/drives/${driveId}/apply`, {})
        this.setMessage('Applied successfully', 'success')
        await this.loadStudentApplications()
      } catch (err) {
        this.setMessage(err.response?.data?.message || 'Failed to apply', 'danger')
      }
    },
    async loadStudentApplications() {
      try {
        const res = await axios.get('/student/applications')
        this.studentApplications = res.data.data || []
      } catch (err) {
        this.setMessage(err.response?.data?.message || 'Failed to load applications', 'danger')
      }
    },
    async exportStudentCsv() {
      try {
        const start = await axios.post('/student/export_csv/start', {})
        const taskId = start.data?.data?.task_id
        if (!taskId) {
          this.setMessage('Failed to start CSV export', 'danger')
          return
        }

        this.setMessage('CSV export started. Preparing file...', 'info')

        let exportData = null
        for (let i = 0; i < 20; i += 1) {
          const statusRes = await axios.get(`/student/export_csv/status/${taskId}`)
          const state = statusRes.data?.data?.state
          if (state === 'SUCCESS') {
            exportData = statusRes.data?.data
            break
          }
          if (state === 'FAILURE') {
            this.setMessage('CSV export failed', 'danger')
            return
          }
          await new Promise((resolve) => setTimeout(resolve, 1000))
        }

        if (!exportData) {
          this.setMessage('CSV export is still processing. Try again in a moment.', 'warning')
          return
        }

        const content = exportData.csv_content || ''
        const filename = exportData.filename || 'student_applications.csv'
        const blob = new Blob([content], { type: 'text/csv;charset=utf-8;' })
        const url = URL.createObjectURL(blob)
        const link = document.createElement('a')
        link.href = url
        link.download = filename
        document.body.appendChild(link)
        link.click()
        document.body.removeChild(link)
        URL.revokeObjectURL(url)
        this.setMessage('CSV export completed', 'success')
      } catch (err) {
        this.setMessage(err.response?.data?.message || 'Failed to export CSV', 'danger')
      }
    },
    async createDrive() {
      try {
        await axios.post('/company/drives', this.companyForm)
        this.setMessage('Drive created', 'success')
        this.companyForm = { title: '', description: '', location: '', deadline: '' }
        await this.loadCompanyDrives()
      } catch (err) {
        this.setMessage(err.response?.data?.message || 'Failed to create drive', 'danger')
      }
    },
    async loadCompanyDrives() {
      try {
        const res = await axios.get('/company/drives')
        this.companyDrives = res.data.data || []
      } catch (err) {
        this.setMessage(err.response?.data?.message || 'Failed to load company drives', 'danger')
      }
    },
    startEditDrive(drive) {
      this.editingDriveId = drive.id
      this.driveEditForm = {
        title: drive.title || '',
        description: drive.description || '',
        location: drive.location || '',
        deadline: drive.deadline || '',
        package_ctc: drive.package_ctc || '',
        eligibility: drive.eligibility || '',
      }
    },
    cancelEditDrive() {
      this.editingDriveId = null
    },
    async saveDriveEdit(driveId) {
      try {
        await axios.put(`/company/drives/${driveId}`, this.driveEditForm)
        this.setMessage('Drive updated and sent for approval', 'success')
        this.editingDriveId = null
        await this.loadCompanyDrives()
      } catch (err) {
        this.setMessage(err.response?.data?.message || 'Failed to edit drive', 'danger')
      }
    },
    async closeDrive(driveId) {
      try {
        await axios.put(`/company/drives/${driveId}/close`, {})
        this.setMessage('Drive closed successfully', 'success')
        await this.loadCompanyDrives()
      } catch (err) {
        this.setMessage(err.response?.data?.message || 'Failed to close drive', 'danger')
      }
    },
    async loadApplicants(driveId) {
      try {
        const res = await axios.get(`/company/drives/${driveId}/applicants`)
        this.applicantsByDrive[driveId] = (res.data.data?.applicants || []).map((item) => ({
          ...item,
          _newStatus: item.status,
        }))
      } catch (err) {
        this.setMessage(err.response?.data?.message || 'Failed to load applicants', 'danger')
      }
    },
    async updateApplicationStatus(applicationId, status, driveId) {
      try {
        await axios.put(
          `/company/applications/${applicationId}/status`,
          { status }
        )
        this.setMessage('Application status updated', 'success')
        await this.loadApplicants(driveId)
      } catch (err) {
        this.setMessage(err.response?.data?.message || 'Failed to update status', 'danger')
      }
    },
    async loadAdminDashboard() {
      try {
        const res = await axios.get('/admin/dashboard')
        this.stats = res.data.data || {}
      } catch (err) {
        this.setMessage(err.response?.data?.message || 'Failed to load dashboard stats', 'danger')
      }
    },
    async loadCompanies() {
      try {
        const res = await axios.get('/admin/companies', {
          params: { q: this.companySearch || undefined }
        })
        this.companies = res.data.data || []
      } catch (err) {
        this.setMessage(err.response?.data?.message || 'Failed to load companies', 'danger')
      }
    },
    async loadStudents() {
      try {
        const res = await axios.get('/admin/students', {
          params: { q: this.studentSearch || undefined }
        })
        this.students = res.data.data || []
      } catch (err) {
        this.setMessage(err.response?.data?.message || 'Failed to load students', 'danger')
      }
    },
    async showAdminView(view) {
      this.adminView = view
      if (view === 'stats') {
        await this.loadAdminDashboard()
        return
      }
      if (view === 'students' && this.students.length === 0) {
        await this.loadStudents()
        return
      }
      if (view === 'companies' && this.companies.length === 0) {
        await this.loadCompanies()
        return
      }
      if (view === 'drives' && this.drives.length === 0) {
        await this.loadDrives()
        return
      }
      if (view === 'applications' && this.applications.length === 0) {
        await this.loadApplications()
      }
    },
    async updateStudentStatus(studentId, isActive) {
      try {
        await axios.put(`/admin/students/${studentId}/status`, { is_active: isActive })
        await this.loadStudents()
        await this.loadAdminDashboard()
      } catch (err) {
        this.setMessage(err.response?.data?.message || 'Failed to update student status', 'danger')
      }
    },
    async updateCompanyStatus(companyId, status) {
      try {
        await axios.put(
          `/admin/company/${companyId}/status`,
          { status }
        )
        await this.loadCompanies()
        await this.loadAdminDashboard()
      } catch (err) {
        this.setMessage(err.response?.data?.message || 'Failed to update company status', 'danger')
      }
    },
    async loadDrives() {
      try {
        const res = await axios.get('/admin/drives', {
          params: { q: this.driveAdminSearch || undefined }
        })
        this.drives = res.data.data || []
      } catch (err) {
        this.setMessage(err.response?.data?.message || 'Failed to load drives', 'danger')
      }
    },
    async loadApplications() {
      try {
        const res = await axios.get('/admin/applications')
        this.applications = res.data.data || []
      } catch (err) {
        this.setMessage(err.response?.data?.message || 'Failed to load applications', 'danger')
      }
    },
    async updateDriveStatus(driveId, status) {
      try {
        await axios.put(
          `/admin/drives/${driveId}/status`,
          { status }
        )
        await this.loadDrives()
        await this.loadAdminDashboard()
      } catch (err) {
        this.setMessage(err.response?.data?.message || 'Failed to update drive status', 'danger')
      }
    },
  },
  async mounted() {
    if (!this.token) {
      this.setMessage('Missing token. Please login again.', 'warning')
      return
    }

    if (this.role === 'student') {
      await this.loadStudentProfile()
      await this.loadStudentDrives()
      await this.loadStudentApplications()
      return
    }

    if (this.role === 'company') {
      await this.loadCompanyDrives()
      return
    }

    if (this.role === 'admin') {
      await this.loadAdminDashboard()
      return
    }

    this.setMessage('Unsupported role in localStorage.', 'warning')
  },
}
</script>

<template>
  <div class="container py-4">
    <div class="d-flex justify-content-between align-items-center mb-3">
      <div>
        <h1 class="h4 mb-0">Placement Portal Dashboard</h1>
        <small class="text-muted">Role: {{ role || 'unknown' }}</small>
      </div>
      <button class="btn btn-outline-danger btn-sm" @click="logout">Logout</button>
    </div>

    <div v-if="message" class="alert" :class="messageClass">{{ message }}</div>

    <section v-if="role === 'student'">
      <div class="card mb-3">
        <div class="card-header d-flex justify-content-between align-items-center">
          <span>My Profile</span>
          <button class="btn btn-primary btn-sm" @click="saveStudentProfile">Save Profile</button>
        </div>
        <div class="card-body row g-2">
          <div class="col-md-4">
            <label class="form-label">Name</label>
            <input v-model.trim="studentProfile.name" class="form-control" />
          </div>
          <div class="col-md-4">
            <label class="form-label">Resume URL</label>
            <input v-model.trim="studentProfile.resume_url" class="form-control" placeholder="https://..." />
          </div>
          <div class="col-md-4">
            <label class="form-label">New Password (optional)</label>
            <input v-model="studentProfile.password" type="password" class="form-control" />
          </div>
        </div>
      </div>

      <div class="card mb-3">
        <div class="card-header d-flex justify-content-between align-items-center">
          <span>Available Drives</span>
          <div class="d-flex gap-2">
            <input v-model.trim="driveSearch" class="form-control form-control-sm" placeholder="Search drives/company/location" />
            <button class="btn btn-primary btn-sm" @click="loadStudentDrives">Search</button>
          </div>
        </div>
        <div class="table-responsive">
          <table class="table table-sm mb-0">
            <thead>
              <tr>
                <th>ID</th>
                <th>Job Title</th>
                <th>Company</th>
                <th>Action</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="drive in studentDrives" :key="drive.id">
                <td>{{ drive.id }}</td>
                <td>{{ drive.job_title || drive.title }}</td>
                <td>{{ drive.company_name || '-' }}</td>
                <td>
                  <button class="btn btn-success btn-sm" @click="applyToDrive(drive.id)">Apply</button>
                </td>
              </tr>
              <tr v-if="studentDrives.length === 0">
                <td colspan="4" class="text-muted">No drives found</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <div class="card">
        <div class="card-header d-flex justify-content-between align-items-center">
          <span>My Applications</span>
          <div class="d-flex gap-2">
            <button class="btn btn-outline-primary btn-sm" @click="loadStudentApplications">Refresh</button>
            <button class="btn btn-outline-success btn-sm" @click="exportStudentCsv">Export CSV</button>
          </div>
        </div>
        <div class="table-responsive">
          <table class="table table-sm mb-0">
            <thead>
              <tr>
                <th>ID</th>
                <th>Drive</th>
                <th>Company</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="application in studentApplications" :key="application.id">
                <td>{{ application.id }}</td>
                <td>{{ application.drive_title || '-' }}</td>
                <td>{{ application.company_name || '-' }}</td>
                <td>{{ application.status }}</td>
              </tr>
              <tr v-if="studentApplications.length === 0">
                <td colspan="4" class="text-muted">No applications found</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </section>

    <section v-else-if="role === 'company'">
      <div class="card mb-3">
        <div class="card-header">Create Drive</div>
        <div class="card-body">
          <form class="row g-2" @submit.prevent="createDrive">
            <div class="col-md-4">
              <input v-model.trim="companyForm.title" class="form-control" placeholder="Job Title" required>
            </div>
            <div class="col-md-3">
              <input v-model.trim="companyForm.location" class="form-control" placeholder="Location">
            </div>
            <div class="col-md-3">
              <input
                v-model.trim="companyForm.deadline"
                type="date"
                class="form-control"
                :min="todayDate"
              >
            </div>
            <div class="col-md-2">
              <button type="submit" class="btn btn-primary w-100">Create</button>
            </div>
            <div class="col-12">
              <textarea v-model.trim="companyForm.description" class="form-control" rows="2" placeholder="Description"></textarea>
            </div>
          </form>
        </div>
      </div>

      <div class="card">
        <div class="card-header d-flex justify-content-between align-items-center">
          <span>My Drives</span>
          <button class="btn btn-outline-primary btn-sm" @click="loadCompanyDrives">Refresh</button>
        </div>
        <div class="table-responsive">
          <table class="table table-sm mb-0">
            <thead>
              <tr>
                <th>ID</th>
                <th>Title</th>
                <th>Status</th>
                <th>Applicants</th>
                <th>Edit</th>
                <th>Close</th>
              </tr>
            </thead>
            <tbody>
              <template v-for="drive in companyDrives" :key="drive.id">
                <tr>
                  <td>{{ drive.id }}</td>
                  <td>{{ drive.job_title || drive.title }}</td>
                  <td>{{ drive.status }}</td>
                  <td>
                    <button class="btn btn-sm btn-primary" @click="loadApplicants(drive.id)">Load Applicants</button>
                  </td>
                  <td>
                    <button class="btn btn-sm btn-outline-secondary" @click="startEditDrive(drive)">Edit</button>
                  </td>
                  <td>
                    <button
                      class="btn btn-sm btn-outline-danger"
                      :disabled="drive.status === 'closed'"
                      @click="closeDrive(drive.id)"
                    >
                      {{ drive.status === 'closed' ? 'Closed' : 'Close Drive' }}
                    </button>
                  </td>
                </tr>
                <tr v-if="editingDriveId === drive.id" class="table-warning">
                  <td colspan="6">
                    <div class="row g-2">
                      <div class="col-md-3">
                        <input v-model.trim="driveEditForm.title" class="form-control form-control-sm" placeholder="Title" />
                      </div>
                      <div class="col-md-2">
                        <input v-model.trim="driveEditForm.location" class="form-control form-control-sm" placeholder="Location" />
                      </div>
                      <div class="col-md-2">
                        <input
                          v-model.trim="driveEditForm.deadline"
                          type="date"
                          class="form-control form-control-sm"
                          :min="todayDate"
                        />
                      </div>
                      <div class="col-md-2">
                        <input v-model.trim="driveEditForm.package_ctc" class="form-control form-control-sm" placeholder="Package" />
                      </div>
                      <div class="col-md-3">
                        <input v-model.trim="driveEditForm.eligibility" class="form-control form-control-sm" placeholder="Eligibility" />
                      </div>
                      <div class="col-12">
                        <textarea v-model.trim="driveEditForm.description" class="form-control form-control-sm" rows="2" placeholder="Description"></textarea>
                      </div>
                      <div class="col-12 d-flex gap-2">
                        <button class="btn btn-success btn-sm" @click="saveDriveEdit(drive.id)">Save</button>
                        <button class="btn btn-outline-secondary btn-sm" @click="cancelEditDrive">Cancel</button>
                      </div>
                    </div>
                  </td>
                </tr>
                <tr v-for="applicant in (applicantsByDrive[drive.id] || [])" :key="`app-${applicant.id}`" class="table-light">
                  <td colspan="2" class="ps-4">
                    {{ applicant.student_name || '-' }} ({{ applicant.student_email || '-' }})
                  </td>
                  <td>{{ applicant.status }}</td>
                  <td>
                    <div class="d-flex gap-1">
                      <select v-model="applicant._newStatus" class="form-select form-select-sm">
                        <option value="shortlisted">shortlisted</option>
                        <option value="selected">selected</option>
                        <option value="rejected">rejected</option>
                      </select>
                      <button
                        class="btn btn-success btn-sm"
                        @click="updateApplicationStatus(applicant.id, applicant._newStatus, drive.id)"
                      >
                        Save
                      </button>
                    </div>
                  </td>
                </tr>
              </template>
              <tr v-if="companyDrives.length === 0">
                <td colspan="6" class="text-muted">No drives found</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </section>

    <section v-else-if="role === 'admin'">
      <div class="d-flex gap-2 mb-3 flex-wrap">
        <button
          class="btn btn-sm"
          :class="adminView === 'stats' ? 'btn-primary' : 'btn-outline-primary'"
          @click="showAdminView('stats')"
        >
          Stats
        </button>
        <button
          class="btn btn-sm"
          :class="adminView === 'students' ? 'btn-primary' : 'btn-outline-primary'"
          @click="showAdminView('students')"
        >
          Students
        </button>
        <button
          class="btn btn-sm"
          :class="adminView === 'drives' ? 'btn-primary' : 'btn-outline-primary'"
          @click="showAdminView('drives')"
        >
          Drives
        </button>
        <button
          class="btn btn-sm"
          :class="adminView === 'companies' ? 'btn-primary' : 'btn-outline-primary'"
          @click="showAdminView('companies')"
        >
          Companies
        </button>
        <button
          class="btn btn-sm"
          :class="adminView === 'applications' ? 'btn-primary' : 'btn-outline-primary'"
          @click="showAdminView('applications')"
        >
          Applications
        </button>
      </div>

      <div v-if="adminView === 'stats'" class="row g-2 mb-3">
        <div class="col-md-4">
          <div class="card"><div class="card-body"><small>Total Users</small><h5>{{ stats.total_users || 0 }}</h5></div></div>
        </div>
        <div class="col-md-4">
          <div class="card"><div class="card-body"><small>Total Companies</small><h5>{{ stats.total_companies || 0 }}</h5></div></div>
        </div>
        <div class="col-md-4">
          <div class="card"><div class="card-body"><small>Total Drives</small><h5>{{ stats.total_drives || 0 }}</h5></div></div>
        </div>
        <div class="col-md-4">
          <div class="card"><div class="card-body"><small>Total Students</small><h5>{{ stats.total_students || 0 }}</h5></div></div>
        </div>
        <div class="col-md-4">
          <div class="card"><div class="card-body"><small>Total Shortlisted</small><h5>{{ stats.total_shortlisted || 0 }}</h5></div></div>
        </div>
        <div class="col-md-4">
          <div class="card"><div class="card-body"><small>Total Placed</small><h5>{{ stats.total_placed || 0 }}</h5></div></div>
        </div>
        <div class="col-md-4">
          <div class="card"><div class="card-body"><small>Total Applications</small><h5>{{ stats.total_applications || 0 }}</h5></div></div>
        </div>
      </div>

      <div v-if="adminView === 'students'" class="card mb-3">
        <div class="card-header d-flex justify-content-between align-items-center">
          <span>Students</span>
          <div class="d-flex gap-2">
            <input v-model.trim="studentSearch" class="form-control form-control-sm" placeholder="Search name/email" />
            <button class="btn btn-primary btn-sm" @click="loadStudents">Search</button>
          </div>
        </div>
        <div class="table-responsive">
          <table class="table table-sm mb-0">
            <thead>
              <tr><th>ID</th><th>Name</th><th>Email</th><th>Applications</th><th>Shortlisted</th><th>Placed</th><th>Active</th><th>Created At</th><th>Action</th></tr>
            </thead>
            <tbody>
              <tr v-for="student in students" :key="student.id">
                <td>{{ student.id }}</td>
                <td>{{ student.name }}</td>
                <td>{{ student.email }}</td>
                <td>{{ student.applications_count }}</td>
                <td>{{ student.shortlisted_count }}</td>
                <td>{{ student.placed_count }}</td>
                <td>{{ student.is_active ? 'Yes' : 'No' }}</td>
                <td>{{ student.created_at }}</td>
                <td>
                  <button
                    v-if="student.is_active"
                    class="btn btn-outline-danger btn-sm"
                    @click="updateStudentStatus(student.id, false)"
                  >
                    Deactivate
                  </button>
                  <button
                    v-else
                    class="btn btn-success btn-sm"
                    @click="updateStudentStatus(student.id, true)"
                  >
                    Activate
                  </button>
                </td>
              </tr>
              <tr v-if="students.length === 0"><td colspan="9" class="text-muted">No students found</td></tr>
            </tbody>
          </table>
        </div>
      </div>

      <div v-if="adminView === 'companies'" class="card mb-3">
        <div class="card-header d-flex justify-content-between align-items-center">
          <span>Companies</span>
          <div class="d-flex gap-2">
            <input v-model.trim="companySearch" class="form-control form-control-sm" placeholder="Search company/name/email" />
            <button class="btn btn-primary btn-sm" @click="loadCompanies">Search</button>
          </div>
        </div>
        <div class="table-responsive">
          <table class="table table-sm mb-0">
            <thead>
              <tr><th>ID</th><th>Name</th><th>Email</th><th>Status</th><th>Active</th><th>Action</th></tr>
            </thead>
            <tbody>
              <tr v-for="company in companies" :key="company.id">
                <td>{{ company.id }}</td>
                <td>{{ company.company_name }}</td>
                <td>{{ company.user_email || '-' }}</td>
                <td>{{ company.status }}</td>
                <td>{{ company.is_active ? 'Yes' : 'No' }}</td>
                <td>
                  <button
                    v-if="company.status !== 'approved'"
                    class="btn btn-success btn-sm me-1"
                    @click="updateCompanyStatus(company.id, 'approved')"
                  >
                    Approve
                  </button>
                  <button
                    v-if="company.status !== 'rejected'"
                    class="btn btn-outline-danger btn-sm"
                    @click="updateCompanyStatus(company.id, 'rejected')"
                  >
                    Reject
                  </button>
                  <button
                    v-if="company.status !== 'blacklisted'"
                    class="btn btn-outline-dark btn-sm ms-1"
                    @click="updateCompanyStatus(company.id, 'blacklisted')"
                  >
                    Blacklist
                  </button>
                </td>
              </tr>
              <tr v-if="companies.length === 0"><td colspan="6" class="text-muted">No companies found</td></tr>
            </tbody>
          </table>
        </div>
      </div>

      <div v-if="adminView === 'drives'" class="card">
        <div class="card-header d-flex justify-content-between align-items-center">
          <span>Drives</span>
          <div class="d-flex gap-2">
            <input v-model.trim="driveAdminSearch" class="form-control form-control-sm" placeholder="Search title/company/location" />
            <button class="btn btn-primary btn-sm" @click="loadDrives">Search</button>
          </div>
        </div>
        <div class="table-responsive">
          <table class="table table-sm mb-0">
            <thead>
              <tr><th>ID</th><th>Title</th><th>Company</th><th>Location</th><th>Deadline</th><th>Status</th><th>Action</th></tr>
            </thead>
            <tbody>
              <tr v-for="drive in drives" :key="drive.id">
                <td>{{ drive.id }}</td>
                <td>{{ drive.job_title || drive.title }}</td>
                <td>{{ drive.company_name || '-' }}</td>
                <td>{{ drive.location || '-' }}</td>
                <td>{{ drive.deadline || '-' }}</td>
                <td>{{ drive.status }}</td>
                <td>
                  <button
                    v-if="drive.status !== 'approved'"
                    class="btn btn-success btn-sm me-1"
                    @click="updateDriveStatus(drive.id, 'approved')"
                  >
                    Approve
                  </button>
                  <button
                    v-if="drive.status !== 'rejected'"
                    class="btn btn-outline-danger btn-sm"
                    @click="updateDriveStatus(drive.id, 'rejected')"
                  >
                    Reject
                  </button>
                </td>
              </tr>
              <tr v-if="drives.length === 0"><td colspan="7" class="text-muted">No drives found</td></tr>
            </tbody>
          </table>
        </div>
      </div>

      <div v-if="adminView === 'applications'" class="card">
        <div class="card-header d-flex justify-content-between align-items-center">
          <span>All Applications</span>
          <button class="btn btn-primary btn-sm" @click="loadApplications">Refresh</button>
        </div>
        <div class="table-responsive">
          <table class="table table-sm mb-0">
            <thead>
              <tr><th>ID</th><th>Student</th><th>Email</th><th>Drive</th><th>Company</th><th>Status</th><th>Applied At</th></tr>
            </thead>
            <tbody>
              <tr v-for="item in applications" :key="item.id">
                <td>{{ item.id }}</td>
                <td>{{ item.student_name || '-' }}</td>
                <td>{{ item.student_email || '-' }}</td>
                <td>{{ item.drive_title || '-' }}</td>
                <td>{{ item.company_name || '-' }}</td>
                <td>{{ item.status }}</td>
                <td>{{ item.applied_at }}</td>
              </tr>
              <tr v-if="applications.length === 0"><td colspan="7" class="text-muted">No applications found</td></tr>
            </tbody>
          </table>
        </div>
      </div>
    </section>

    <section v-else class="alert alert-secondary">
      Unsupported role. Please login again.
    </section>
  </div>
</template>
