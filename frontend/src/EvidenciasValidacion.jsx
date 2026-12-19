
import { useState } from 'react'

const API = '/api-pruebas/evidencias-validacion'

const escenarios = [
  ['coincide', 'Datos coincidentes'],
  ['monto_distinto', 'Monto diferente'],
  ['ticket_distinto', 'Ticket diferente'],
]

const resultados = [
  'COINCIDENCIA_SIMULADA',
  'INCONSISTENCIA_SIMULADA',
]

const campo = {
  padding: '10px 12px',
  border: '1px solid #d6dce5',
  borderRadius: 8,
  font: 'inherit',
  width: '100%',
  boxSizing: 'border-box',
}

const boton = {
  padding: '10px 16px',
  backgroundColor: '#167d6a',
  color: '#ffffff',
  border: 0,
  borderRadius: 8,
  fontWeight: 600,
}

function formatoFecha(fecha) {
  return new Date(fecha).toLocaleString('es-CL', {
    timeZone: 'America/Santiago',
  })
}

async function consultarAPI(url, opciones = {}) {
  const respuesta = await fetch(url, opciones)

  const datos = await respuesta.json().catch(() => null)

  if (!respuesta.ok) {
    throw new Error(
      typeof datos?.detail === 'string'
        ? datos.detail
        : `Error HTTP ${respuesta.status}`
    )
  }

  if (datos === null) {
    throw new Error('Respuesta inesperada del servidor.')
  }

  return datos
}


function RegistroSimulacion({ intento }) {
  const [escenario, setEscenario] = useState('coincide')
  const [motivo, setMotivo] = useState('')
  const [observaciones, setObservaciones] = useState('')
  const [guardando, setGuardando] = useState(false)
  const [registro, setRegistro] = useState(null)
  const [error, setError] = useState('')

  async function registrar(evento) {
    evento.preventDefault()

    if (guardando) return

    if (intento.estado !== 'VERIFICACION_PENDIENTE') {
      setError('El intento no esta pendiente de verificacion.')
      return
    }

    if (!motivo.trim()) {
      setError('Ingresa el motivo de verificacion.')
      return
    }

    setGuardando(true)
    setRegistro(null)
    setError('')

    try {
      const datos = await consultarAPI(
        `${API}/simulacion-rf08`,
        {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
          },
          body: JSON.stringify({
            intento_id: Number(intento.id),
            escenario,
            motivo: motivo.trim(),
            observaciones: observaciones.trim() || null,
          }),
        }
      )

      if (
        datos.origen !== 'SIMULADO' ||
        Number(datos.intento_id) !== Number(intento.id)
      ) {
        throw new Error('Resultado de evidencia inesperado.')
      }

      setRegistro(datos)

    } catch (err) {
      setError(err.message || 'No fue posible confirmar el registro.')

    } finally {
      setGuardando(false)
    }
  }

  return (
    <div style={{ textAlign: 'left', marginTop: 18 }}>

      <h3>RF09 - Registrar evidencia de simulación</h3>

      <p>
        Intento #{intento.id} | Venta #{intento.venta_id}
      </p>

      <p style={{ color: '#64748b' }}>
        Ejecución exclusivamente simulada.
        No consulta Getnet ni aprueba pagos.
      </p>

      <form
        onSubmit={registrar}
        style={{ display: 'grid', gap: 14 }}
      >
        <label>
          Escenario
          <select
            style={campo}
            value={escenario}
            disabled={guardando}
            onChange={(e) => setEscenario(e.target.value)}
          >
            {escenarios.map(([codigo, nombre]) => (
              <option key={codigo} value={codigo}>
                {nombre}
              </option>
            ))}
          </select>
        </label>

        <label>
          Motivo de verificación
          <input
            style={campo}
            value={motivo}
            maxLength={250}
            required
            disabled={guardando}
            onChange={(e) => setMotivo(e.target.value)}
          />
        </label>

        <label>
          Observaciones adicionales
          <textarea
            style={campo}
            value={observaciones}
            maxLength={500}
            rows={3}
            disabled={guardando}
            onChange={(e) => setObservaciones(e.target.value)}
          />
        </label>

        <button
          style={boton}
          type="submit"
          disabled={guardando}
        >
          {guardando
            ? 'Registrando...'
            : 'Ejecutar y registrar simulación'}
        </button>
      </form>

      {error && (
        <p role="alert" style={{ color: '#b42318' }}>
          {error}
        </p>
      )}

      {registro && (
        <div
          role="status"
          style={{
            marginTop: 16,
            padding: 16,
            borderRadius: 10,
            backgroundColor: '#eff6ff',
            color: '#1e3a8a',
            overflowWrap: 'anywhere',
          }}
        >
          <strong>Evidencia registrada correctamente</strong>
          <p>ID evidencia: {registro.id}</p>
          <p>Escenario: {registro.escenario}</p>
          <p>Resultado: {registro.resultado}</p>
          <p>Origen: {registro.origen}</p>
          <p>Fecha: {formatoFecha(registro.fecha_creacion)}</p>
          <p>Referencia: {registro.referencia_evidencia}</p>
          <p>Pago aprobado: No</p>
          <small>{registro.observaciones}</small>
        </div>
      )}

    </div>
  )
}


function HistorialValidaciones() {
  const [escenario, setEscenario] = useState('')
  const [resultado, setResultado] = useState('')
  const [registros, setRegistros] = useState([])
  const [detalle, setDetalle] = useState(null)
  const [consultado, setConsultado] = useState(false)
  const [cargando, setCargando] = useState(false)
  const [error, setError] = useState('')

  async function consultarHistorial(evento) {
    evento.preventDefault()

    setCargando(true)
    setError('')
    setDetalle(null)
    setConsultado(false)
    setRegistros([])

    try {
      const parametros = new URLSearchParams()

      if (escenario) {
        parametros.set('escenario', escenario)
      }

      if (resultado) {
        parametros.set('resultado', resultado)
      }

      parametros.set('limite', '50')

      const datos = await consultarAPI(
        `${API}?${parametros.toString()}`
      )

      if (!Array.isArray(datos)) {
        throw new Error('Formato de historial inesperado.')
      }

      setRegistros(datos)
      setConsultado(true)

    } catch (err) {
      setError(err.message)

    } finally {
      setCargando(false)
    }
  }

  async function consultarDetalle(id) {
    setCargando(true)
    setDetalle(null)
    setError('')

    try {
      const datos = await consultarAPI(`${API}/${id}`)
      setDetalle(datos)

    } catch (err) {
      setError(err.message)

    } finally {
      setCargando(false)
    }
  }

  return (
    <div style={{ textAlign: 'left', marginTop: 24 }}>

      <h3>RF10 - Historial de validaciones</h3>

      <p>
        Consulta las últimas 50 evidencias que
        coincidan con los filtros seleccionados.
      </p>

      <form
        onSubmit={consultarHistorial}
        style={{ display: 'grid', gap: 12 }}
      >
        <label>
          Escenario
          <select
            style={campo}
            value={escenario}
            disabled={cargando}
            onChange={(e) => setEscenario(e.target.value)}
          >
            <option value="">Todos los escenarios</option>

            {escenarios.map(([codigo, nombre]) => (
              <option key={codigo} value={codigo}>
                {nombre}
              </option>
            ))}
          </select>
        </label>

        <label>
          Resultado
          <select
            style={campo}
            value={resultado}
            disabled={cargando}
            onChange={(e) => setResultado(e.target.value)}
          >
            <option value="">Todos los resultados</option>

            {resultados.map((valor) => (
              <option key={valor} value={valor}>
                {valor}
              </option>
            ))}
          </select>
        </label>

        <button
          type="submit"
          style={boton}
          disabled={cargando}
        >
          {cargando ? 'Consultando...' : 'Consultar historial'}
        </button>
      </form>

      {error && (
        <p role="alert" style={{ color: '#b42318' }}>
          {error}
        </p>
      )}

      {consultado && (
        <p>Registros mostrados: {registros.length}</p>
      )}

      {consultado && registros.length === 0 && (
        <p>No se encontraron evidencias.</p>
      )}

      <div style={{ display: 'grid', gap: 12 }}>
        {registros.map((item) => (
          <div
            key={item.id}
            style={{
              padding: 16,
              border: '1px solid #dbe3ed',
              borderRadius: 10,
              overflowWrap: 'anywhere',
            }}
          >
            <strong>Evidencia #{item.id}</strong>

            <p>Intento: {item.intento_id}</p>
            <p>Escenario: {item.escenario}</p>
            <p>Resultado: {item.resultado}</p>
            <p>Origen: {item.origen}</p>
            <p>Fecha: {formatoFecha(item.fecha_creacion)}</p>

            <button
              type="button"
              style={boton}
              disabled={cargando}
              onClick={() => consultarDetalle(item.id)}
            >
              Ver detalle
            </button>
          </div>
        ))}
      </div>

      {detalle && (
        <div
          style={{
            marginTop: 18,
            padding: 16,
            border: '1px solid #dbe3ed',
            borderRadius: 10,
            overflowWrap: 'anywhere',
          }}
        >
          <h4>Detalle de evidencia #{detalle.id}</h4>

          <p>Intento: {detalle.intento_id}</p>
          <p>Escenario: {detalle.escenario}</p>
          <p>Resultado: {detalle.resultado}</p>
          <p>Origen: {detalle.origen}</p>
          <p>Fecha: {formatoFecha(detalle.fecha_creacion)}</p>
          <p>Referencia: {detalle.referencia_evidencia}</p>

          <p>
            Tipo de registro: {
              detalle.referencia_evidencia.startsWith('RF08-EJEC-')
                ? 'Ejecución registrada por el backend'
                : 'Evidencia declarada'
            }
          </p>

          <p>Observaciones: {detalle.observaciones || 'Sin observaciones'}</p>

          <button
            type="button"
            onClick={() => setDetalle(null)}
          >
            Cerrar detalle
          </button>
        </div>
      )}

    </div>
  )
}


export default function EvidenciasValidacion({ intento }) {
  return (
    <section className="panel" style={{ marginTop: 24 }}>

      <div className="panel-titulo">
        <h2>Evidencias de validación C2C</h2>
      </div>

      {intento?.estado === 'VERIFICACION_PENDIENTE' ? (
        <RegistroSimulacion
          key={intento.id}
          intento={intento}
        />
      ) : (
        <p>
          Selecciona un intento pendiente de verificación
          para ejecutar y registrar una simulación.
        </p>
      )}

      <HistorialValidaciones />

    </section>
  )
}
