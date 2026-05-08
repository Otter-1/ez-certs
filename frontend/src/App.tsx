import { useState } from 'react'

type TextColor = {
  r: number
  g: number
  b: number
}

const apiBaseUrl = import.meta.env.VITE_API_BASE_URL || '/api'

function App() {
  const [apiKey, setApiKey] = useState('default_secret_key')
  const [sessionId, setSessionId] = useState<string | null>(null)
  const [step, setStep] = useState(0)
  const [message, setMessage] = useState<string | null>(null)
  const [templateFile, setTemplateFile] = useState<File | null>(null)
  const [csvFile, setCsvFile] = useState<File | null>(null)
  const [fontPath, setFontPath] = useState('/app/fonts/roboto.ttf')
  const [fontSize, setFontSize] = useState(150)
  const [textX, setTextX] = useState(1000)
  const [textY, setTextY] = useState(720)
  const [textColor, setTextColor] = useState<TextColor>({ r: 12, g: 38, b: 75 })
  const [outputFormat, setOutputFormat] = useState('PNG')
  const [loading, setLoading] = useState(false)

  const updateMessage = (text: string) => {
    setMessage(text)
    window.setTimeout(() => setMessage(null), 6000)
  }

  const handleLogin = async () => {
    setLoading(true)
    try {
      console.log('=== Login Start ===')
      const response = await fetch(`${apiBaseUrl}/auth/login?api_key=${encodeURIComponent(apiKey)}`, {
        method: 'POST',
      })
      const data = await response.json()
      console.log('Login response:', data)
      if (!response.ok) {
        throw new Error(data.detail?.message || 'Login failed')
      }
      setSessionId(data.session_id)
      setStep(1)
      updateMessage('Logged in successfully. Upload a template to continue.')
      console.log('=== Login Success. Session ID:', data.session_id)
    } catch (error) {
      console.error('Login error:', error)
      updateMessage((error as Error).message)
    } finally {
      setLoading(false)
    }
  }

  const handleUpload = async () => {
    if (!templateFile || !sessionId) return
    setLoading(true)
    try {
      const form = new FormData()
      form.append('file', templateFile)
      const response = await fetch(`${apiBaseUrl}/templates/upload?session_id=${encodeURIComponent(sessionId)}`, {
        method: 'POST',
        body: form,
      })
      const data = await response.json()
      if (!response.ok) {
        throw new Error(data.detail?.message || 'Upload failed')
      }
      setStep(2)
      updateMessage('Template uploaded successfully. Configure certificate text next.')
    } catch (error) {
      updateMessage((error as Error).message)
    } finally {
      setLoading(false)
    }
  }

  const handleConfigure = async () => {
    if (!sessionId) return
    setLoading(true)
    try {
      const query = new URLSearchParams({
        session_id: sessionId,
        font_path: fontPath,
        font_size: fontSize.toString(),
        text_x: textX.toString(),
        text_y: textY.toString(),
        text_color_r: textColor.r.toString(),
        text_color_g: textColor.g.toString(),
        text_color_b: textColor.b.toString(),
        output_format: outputFormat,
      })
      const response = await fetch(`${apiBaseUrl}/certificates/configure?${query.toString()}`, {
        method: 'POST',
      })
      const data = await response.json()
      if (!response.ok) {
        throw new Error(data.detail?.message || 'Configuration failed')
      }
      setStep(3)
      updateMessage('Configuration saved. Upload a names CSV to generate certificates.')
    } catch (error) {
      updateMessage((error as Error).message)
    } finally {
      setLoading(false)
    }
  }

  const handleGenerate = async () => {
    if (!csvFile || !sessionId) {
      console.log('Generate guard: csvFile=', !!csvFile, 'sessionId=', !!sessionId)
      return
    }
    setLoading(true)
    try {
      console.log('=== Generate Start ===')
      console.log('Session ID:', sessionId)
      console.log('CSV File:', csvFile.name, csvFile.type, csvFile.size, 'bytes')
      
      const form = new FormData()
      form.append('csv_file', csvFile)
      
      const url = `${apiBaseUrl}/certificates/generate?session_id=${encodeURIComponent(sessionId)}`
      console.log('Request URL:', url)
      console.log('Request body FormData keys:', Array.from(form.entries()).map(([k, v]) => `${k}: ${v instanceof File ? v.name : v}`))
      
      const response = await fetch(url, {
        method: 'POST',
        body: form,
      })
      
      console.log('Response status:', response.status, response.statusText)
      console.log('Response headers:', {
        'content-type': response.headers.get('content-type'),
        'content-length': response.headers.get('content-length'),
      })
      
      if (!response.ok) {
        const responseText = await response.text()
        console.log('Error response text:', responseText)
        try {
          const data = JSON.parse(responseText)
          throw new Error(data.detail?.message || data.message || `Server error: ${response.status}`)
        } catch (_jsonError) {
          throw new Error(`Server error (${response.status}): ${responseText.slice(0, 300)}`)
        }
      }
      
      const blob = await response.blob()
      console.log('Response blob size:', blob.size, 'bytes')
      const url2 = URL.createObjectURL(blob)
      const anchor = document.createElement('a')
      anchor.href = url2
      anchor.download = 'certificates.zip'
      document.body.appendChild(anchor)
      anchor.click()
      anchor.remove()
      URL.revokeObjectURL(url2)
      setStep(4)
      updateMessage('Certificates generated! Your ZIP download should start automatically.')
      console.log('=== Generate Success ===')
    } catch (error) {
      console.error('=== Generate Error ===', error)
      updateMessage((error as Error).message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 px-4 py-8">
      <div className="mx-auto max-w-4xl rounded-3xl border border-slate-700 bg-slate-900/90 p-8 shadow-2xl shadow-slate-900/30">
        <header className="mb-8">
          <h1 className="text-4xl font-bold tracking-tight text-white">EZ Certs</h1>
          <p className="mt-2 text-slate-400">Generate certificate batches from a template and a names CSV.</p>
        </header>

        {message ? <div className="mb-6 rounded-2xl bg-slate-800/90 p-4 text-sky-200">{message}</div> : null}

        <section className="space-y-8">
          <div className="rounded-2xl bg-slate-950/80 p-6 ring-1 ring-slate-800">
            <h2 className="text-2xl font-semibold text-white">1. Login</h2>
            <p className="mt-2 text-slate-400">Authenticate with the API key to start a session.</p>
            <div className="mt-4 grid gap-4 sm:grid-cols-[1fr_auto]">
              <input
                value={apiKey}
                onChange={(event) => setApiKey(event.target.value)}
                className="rounded-2xl border border-slate-700 bg-slate-900 p-3 text-slate-100 outline-none focus:border-sky-500"
                placeholder="API Key"
              />
              <button
                disabled={loading}
                onClick={handleLogin}
                className="rounded-2xl bg-sky-600 px-6 py-3 font-semibold text-white transition hover:bg-sky-500 disabled:cursor-not-allowed disabled:opacity-60"
              >
                Start Session
              </button>
            </div>
            {sessionId ? <p className="mt-3 text-slate-400">Session ID: <span className="font-mono text-slate-200">{sessionId}</span></p> : null}
          </div>

          <div className="rounded-2xl bg-slate-950/80 p-6 ring-1 ring-slate-800">
            <h2 className="text-2xl font-semibold text-white">2. Upload Template</h2>
            <p className="mt-2 text-slate-400">Upload the certificate background image to use for generation.</p>
            <div className="mt-4 grid gap-4 sm:grid-cols-[1fr_auto]">
              <input
                type="file"
                accept="image/png,image/jpeg"
                onChange={(event) => setTemplateFile(event.target.files?.[0] ?? null)}
                className="rounded-2xl border border-slate-700 bg-slate-900 p-3 text-slate-100"
              />
              <button
                disabled={!templateFile || !sessionId || loading}
                onClick={handleUpload}
                className="rounded-2xl bg-emerald-600 px-6 py-3 font-semibold text-white transition hover:bg-emerald-500 disabled:cursor-not-allowed disabled:opacity-60"
              >
                Upload
              </button>
            </div>
            <p className="mt-3 text-slate-400">Current step: <span className="font-semibold text-slate-100">{step >= 1 ? 'Ready' : 'Waiting for login'}</span></p>
          </div>

          <div className="rounded-2xl bg-slate-950/80 p-6 ring-1 ring-slate-800">
            <h2 className="text-2xl font-semibold text-white">3. Configure Text</h2>
            <div className="mt-4 grid gap-4 sm:grid-cols-2">
              <label className="space-y-2 text-slate-300">
                Font path
                <input
                  value={fontPath}
                  onChange={(event) => setFontPath(event.target.value)}
                  className="w-full rounded-2xl border border-slate-700 bg-slate-900 p-3 text-slate-100"
                />
              </label>
              <label className="space-y-2 text-slate-300">
                Font size
                <input
                  type="number"
                  min={8}
                  max={500}
                  value={fontSize}
                  onChange={(event) => setFontSize(Number(event.target.value))}
                  className="w-full rounded-2xl border border-slate-700 bg-slate-900 p-3 text-slate-100"
                />
              </label>
              <label className="space-y-2 text-slate-300">
                Text X
                <input
                  type="number"
                  value={textX}
                  onChange={(event) => setTextX(Number(event.target.value))}
                  className="w-full rounded-2xl border border-slate-700 bg-slate-900 p-3 text-slate-100"
                />
              </label>
              <label className="space-y-2 text-slate-300">
                Text Y
                <input
                  type="number"
                  value={textY}
                  onChange={(event) => setTextY(Number(event.target.value))}
                  className="w-full rounded-2xl border border-slate-700 bg-slate-900 p-3 text-slate-100"
                />
              </label>
              <label className="space-y-2 text-slate-300 sm:col-span-2">
                Output format
                <select
                  value={outputFormat}
                  onChange={(event) => setOutputFormat(event.target.value)}
                  className="w-full rounded-2xl border border-slate-700 bg-slate-900 p-3 text-slate-100"
                >
                  <option>PNG</option>
                  <option>JPG</option>
                  <option>JPEG</option>
                </select>
              </label>
              <div className="space-y-2 text-slate-300 sm:col-span-2">
                <span>Text color</span>
                <div className="grid gap-3 sm:grid-cols-3">
                  {(['r', 'g', 'b'] as const).map((channel) => (
                    <label key={channel} className="space-y-2">
                      <span className="text-sm text-slate-400 uppercase tracking-[0.2em]">{channel}</span>
                      <input
                        type="number"
                        min={0}
                        max={255}
                        value={textColor[channel]}
                        onChange={(event) => setTextColor({ ...textColor, [channel]: Number(event.target.value) })}
                        className="w-full rounded-2xl border border-slate-700 bg-slate-900 p-3 text-slate-100"
                      />
                    </label>
                  ))}
                </div>
              </div>
            </div>
            <div className="mt-6 flex flex-col gap-3 sm:flex-row">
              <button
                disabled={!sessionId || step < 1 || loading}
                onClick={handleConfigure}
                className="rounded-2xl bg-amber-600 px-6 py-3 font-semibold text-slate-950 transition hover:bg-amber-500 disabled:cursor-not-allowed disabled:opacity-60"
              >
                Save Configuration
              </button>
              <span className="text-slate-400">Step status: {step >= 2 ? 'Configured' : 'Waiting for upload'}</span>
            </div>
          </div>

          <div className="rounded-2xl bg-slate-950/80 p-6 ring-1 ring-slate-800">
            <h2 className="text-2xl font-semibold text-white">4. Generate Certificates</h2>
            <p className="mt-2 text-slate-400">Upload a CSV file with a `Name` column and download a ZIP of certificates.</p>
            <div className="mt-4 grid gap-4 sm:grid-cols-[1fr_auto]">
              <input
                type="file"
                accept=".csv,text/csv,application/vnd.ms-excel,application/octet-stream"
                onChange={(event) => {
                  const file = event.target.files?.[0] ?? null
                  setCsvFile(file)
                  if (file) {
                    console.log('CSV file selected:', file.name, file.type, file.size)
                  }
                }}
                className="rounded-2xl border border-slate-700 bg-slate-900 p-3 text-slate-100"
              />
              <button
                disabled={!csvFile || !sessionId || step < 3 || loading}
                onClick={() => {
                  console.log('Generate clicked. State:', { csvFile: !!csvFile, sessionId: !!sessionId, step, loading })
                  handleGenerate()
                }}
                className="rounded-2xl bg-fuchsia-600 px-6 py-3 font-semibold text-white transition hover:bg-fuchsia-500 disabled:cursor-not-allowed disabled:opacity-60"
              >
                Generate ZIP
              </button>
            </div>
            <p className="mt-3 text-slate-400">Ready: {step >= 3 ? 'Yes' : 'No'} | CSV selected: {csvFile ? 'Yes' : 'No'}</p>
          </div>
        </section>
      </div>
    </div>
  )
}

export default App
