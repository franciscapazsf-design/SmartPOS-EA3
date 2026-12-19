import { useEffect, useState } from 'react'

const API =
  '/api-pruebas/evidencias-validacion/matriz/escenarios'

const estados = [
  'DISPONIBLE',
  'EJECUTADO',
  'SIMULADO',
  'PENDIENTE',
]

const nombresEntorno = {
  SIMULACION_LOCAL: 'Simulacion local',
  PRUEBA_AUTOMATIZADA_LOCAL: 'Prueba automatizada local',
  NO_ACREDITADO: 'No acreditado',
}

const colores = {
  DISPONIBLE: {
    fondo: '#e0f2fe',
    texto: '#075985',
  },
  EJECUTADO: {
    fondo: '#dcfce7',
    texto: '#166534',
  },
  SIMULADO: {
    fondo: '#e0f2fe',
    texto: '#164e63',
  },
  PENDIENTE: {
    fondo: '#fef3c7',
    texto: '#92400e',
  },
}

const tarjeta = {
  padding: 18,
  border: '1px solid #e2e8f0',
  borderRadius: 12,
  background: '#f8fafc',
}

const boton = {
  padding: '10px 16px',
  background: '#164e63',
  color: '#ffffff',
  border: 0,
  borderRadius: 8,
  fontWeight: 600,
}

function EtiquetaEstado({ estado }) {

  const color = colores[estado] || colores.PENDIENTE

  return (
    <span style={{
      display: 'inline-block',
      padding: '6px 10px',
      borderRadius: 8,
      fontSize: 11,
      fontWeight: 700,
      background: color.fondo,
      color: color.texto,
    }}>
      {estado}
    </span>
  )
}

function Indicador({ titulo, valor }) {
  return (
    <div style={tarjeta}>
      <div style={{
        color: '#475569',
        fontSize: 13,
      }}>
        {titulo}
      </div>

      <strong style={{
        display: 'block',
        fontSize: 30,
        color: '#164e63',
        marginTop: 10,
      }}>
        {valor}
      </strong>
    </div>
  )
}

function validarMatriz(datos) {

  if (!Array.isArray(datos)) {
    throw new Error('Formato de matriz inesperado.')
  }

  const codigos = new Set()

  for (const fila of datos) {

    if (
      !fila ||
      typeof fila.codigo !== 'string' ||
      typeof fila.nombre !== 'string' ||
      typeof fila.categoria !== 'string' ||
      typeof fila.entorno !== 'string' ||
      typeof fila.respaldo !== 'string' ||
      typeof fila.observacion !== 'string' ||
      !estados.includes(fila.estado) ||
      !Number.isSafeInteger(
        fila.evidencias_registradas
      ) ||
      !Number.isSafeInteger(
        fila.ejecuciones_registradas
      ) ||
      fila.evidencias_registradas < 0 ||
      fila.ejecuciones_registradas < 0 ||
      fila.ejecuciones_registradas >
        fila.evidencias_registradas ||
      codigos.has(fila.codigo)
    ) {
      throw new Error('Datos de cobertura inconsistentes.')
    }

    codigos.add(fila.codigo)
  }
}

export default function MatrizEscenarios() {

  const [matriz, setMatriz] = useState([])
  const [cargando, setCargando] = useState(true)
  const [error, setError] = useState('')
  const [filtro, setFiltro] = useState('')
  const [actualizacion, setActualizacion] = useState(0)
  const [fechaConsulta, setFechaConsulta] = useState(null)

  useEffect(() => {

    const controlador = new AbortController()

    async function cargarMatriz() {

      setCargando(true)
      setError('')
      setMatriz([])
      setFechaConsulta(null)

      try {

        const respuesta = await fetch(API, {
          method: 'GET',
          signal: controlador.signal,
          cache: 'no-store',
        })

        if (!respuesta.ok) {
          throw new Error(`Error HTTP ${respuesta.status}`)
        }

        const datos = await respuesta.json()

        validarMatriz(datos)

        if (!controlador.signal.aborted) {
          setMatriz(datos)
          setFechaConsulta(new Date())
        }

      } catch (err) {

        if (!controlador.signal.aborted) {
          setError(
            err.message || 'No fue posible consultar la matriz.'
          )
        }

      } finally {

        if (!controlador.signal.aborted) {
          setCargando(false)
        }
      }
    }

    cargarMatriz()

    return () => controlador.abort()

  }, [actualizacion])

  const contarEstado = (estado) =>
    matriz.filter(
      fila => fila.estado === estado
    ).length

  const totalEvidencias = matriz.reduce(
    (total, fila) => total + fila.evidencias_registradas,
    0
  )

  const totalEjecuciones = matriz.reduce(
    (total, fila) => total + fila.ejecuciones_registradas,
    0
  )

  const visibles = matriz.filter(
    fila => !filtro || fila.estado === filtro
  )

  return (
    <section
      className="panel"
      style={{
        marginTop: 24,
        textAlign: 'left',
      }}
    >

      <div style={{
        display: 'flex',
        justifyContent: 'space-between',
        alignItems: 'center',
        flexWrap: 'wrap',
        gap: 12,
      }}>

        <h2>Matriz de escenarios de validación C2C</h2>

        <span style={{
          background: '#e0f2fe',
          color: '#075985',
          padding: '7px 12px',
          borderRadius: 999,
          fontSize: 11,
          fontWeight: 700,
        }}>
          RF12 - SOLO LECTURA
        </span>

      </div>

      <p style={{ color: '#64748b' }}>
        Consulta la cobertura técnica de los escenarios
        documentados para la validación de integraciones C2C.
      </p>

      <button
        type="button"
        style={boton}
        disabled={cargando}
        onClick={() => setActualizacion(n => n + 1)}
      >
        {cargando ? 'Consultando...' : 'Actualizar matriz'}
      </button>

      {cargando && (
        <p role="status">
          Consultando matriz de escenarios...
        </p>
      )}

      {error && (
        <p role="alert" style={{ color: '#b42318' }}>
          {error}
        </p>
      )}

      {!cargando && !error && fechaConsulta && (
        <>

          <div style={{
            display: 'grid',
            gridTemplateColumns:
              'repeat(auto-fit, minmax(160px, 1fr))',
            gap: 12,
            marginTop: 20,
          }}>

            <Indicador
              titulo="Escenarios documentados"
              valor={matriz.length}
            />

            <Indicador
              titulo="Disponibles"
              valor={contarEstado('DISPONIBLE')}
            />

            <Indicador
              titulo="Simulados"
              valor={contarEstado('SIMULADO')}
            />

            <Indicador
              titulo="Ejecutados"
              valor={contarEstado('EJECUTADO')}
            />

            <Indicador
              titulo="Pendientes"
              valor={contarEstado('PENDIENTE')}
            />

          </div>

          <div style={{
            ...tarjeta,
            marginTop: 18,
          }}>
            <p>
              Evidencias persistidas:
              {' '}<strong>{totalEvidencias}</strong>
            </p>

            <p>
              Ejecuciones registradas en BD:
              {' '}<strong>{totalEjecuciones}</strong>
            </p>

            <small>
              Las pruebas documentales se identifican por
              su respaldo y no se contabilizan como
              ejecuciones persistidas.
            </small>
          </div>

          <label style={{
            display: 'grid',
            gap: 8,
            marginTop: 20,
            marginBottom: 16,
          }}>
            Filtrar por estado

            <select
              value={filtro}
              onChange={e => setFiltro(e.target.value)}
              style={{
                padding: '10px 12px',
                borderRadius: 8,
                border: '1px solid #cbd5e1',
                font: 'inherit',
              }}
            >
              <option value="">
                Todos los estados
              </option>

              {estados.map(estado => (
                <option
                  key={estado}
                  value={estado}
                >
                  {estado}
                </option>
              ))}

            </select>
          </label>

          <p>
            Escenarios mostrados: {visibles.length}
          </p>

          {visibles.length === 0 && (
            <p>
              No existen escenarios con el estado seleccionado.
            </p>
          )}

          <div style={{
            display: 'grid',
            gap: 14,
          }}>

            {visibles.map(fila => (
              <article
                key={fila.codigo}
                style={{
                  ...tarjeta,
                  background: '#ffffff',
                  overflowWrap: 'anywhere',
                }}
              >

                <div style={{
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                  flexWrap: 'wrap',
                  gap: 10,
                }}>

                  <strong>{fila.nombre}</strong>

                  <EtiquetaEstado
                    estado={fila.estado}
                  />

                </div>

                <p>
                  Categoria: {fila.categoria}
                </p>

                <p>
                  Entorno: {
                    nombresEntorno[fila.entorno] ||
                    fila.entorno
                  }
                </p>

                <p>
                  Evidencias registradas:
                  {' '}{fila.evidencias_registradas}
                </p>

                <p>
                  Ejecuciones registradas:
                  {' '}{fila.ejecuciones_registradas}
                </p>

                <p>
                  Respaldo: {fila.respaldo}
                </p>

                <div style={{
                  padding: 12,
                  background: '#f8fafc',
                  borderRadius: 8,
                  color: '#475569',
                  fontSize: 13,
                }}>
                  {fila.observacion}
                </div>

              </article>
            ))}

          </div>

          <p style={{
            color: '#64748b',
            fontSize: 13,
            marginTop: 20,
          }}>
            La matriz informa la cobertura técnica
            del prototipo. No constituye una certificación
            oficial de Getnet ni acredita operaciones
            financieras reales inexistentes.
          </p>

          <small style={{ color: '#64748b' }}>
            Última consulta: {
              fechaConsulta.toLocaleString('es-CL', {
                timeZone: 'America/Santiago',
              })
            }
          </small>

        </>
      )}

    </section>
  )
}
