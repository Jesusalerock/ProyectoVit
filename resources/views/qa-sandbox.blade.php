<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Entorno de Pruebas QA - Sandbox</title>
    <script src="https://cdn.tailwindcss.com"></script>
</head>
<body class="bg-gray-100 p-8">

    <div class="max-w-4xl mx-auto bg-white p-6 rounded-lg shadow-md">
        <h1 class="text-2xl font-bold text-gray-800 mb-6">Módulo Sandbox para Automatización QA</h1>

        <!-- SECCIÓN 1: PRUEBAS DE ACCESIBILIDAD (WCAG 2.1 AA) -->
        <section class="mb-8 border-b pb-6">
            <h2 class="text-xl font-semibold mb-4 text-gray-700">1. Casos de Prueba para Accesibilidad (WCAG)</h2>
            
            <!-- Fallo Intencional 1: Contraste insuficiente (Bajo ratio < 4.5:1) -->
            <div class="p-4 bg-white mb-4 rounded border">
                <span style="color: #a3a3a3; background-color: #ffffff;" class="font-bold">
                    [FAIL WCAG 1.4.3] Texto con contraste gris claro (Ratio 2.6:1)
                </span>
            </div>

            <!-- Fallo Intencional 2: Imagen sin etiqueta ALT (WCAG 1.1.1) -->
            <div class="mb-4">
                <p class="text-sm font-medium mb-1">Imagen sin atributo alt:</p>
                <img src="https://via.placeholder.com/150" class="border">
            </div>

            <!-- Fallo Intencional 3: Input sin label asociado (WCAG 4.1.2) -->
            <div class="mb-4">
                <p class="text-sm font-medium mb-1">Input huérfano (Sin label ni aria-label):</p>
                <input type="text" id="campo_sin_label" placeholder="Campo desprovisto de label" class="border p-2 w-full rounded">
            </div>
        </section>


        <!-- SECCIÓN 2: AUTOMATIZACIÓN DE FORMULARIOS CON FAKER -->
        <section class="mb-8 border-b pb-6">
            <h2 class="text-xl font-semibold mb-4 text-gray-700">2. Inyección de Datos con Faker (Playwright)</h2>
            
            <form id="qa-faker-form" action="{{ route('qa.store') }}" method="POST" class="space-y-4">
                @csrf
                <div>
                    <label for="nombre" class="block text-sm font-medium text-gray-700">Nombre Completo</label>
                    <input type="text" name="nombre" id="nombre" class="mt-1 block w-full rounded-md border-gray-300 border p-2 shadow-sm" required>
                </div>

                <div>
                    <label for="email" class="block text-sm font-medium text-gray-700">Correo Electrónico</label>
                    <input type="email" name="email" id="email" class="mt-1 block w-full rounded-md border-gray-300 border p-2 shadow-sm" required>
                </div>

                <div>
                    <label for="telefono" class="block text-sm font-medium text-gray-700">Teléfono</label>
                    <input type="text" name="telefono" id="telefono" class="mt-1 block w-full rounded-md border-gray-300 border p-2 shadow-sm" required>
                </div>

                <div>
                    <label for="cedula" class="block text-sm font-medium text-gray-700">Cédula / Identificación</label>
                    <input type="text" name="cedula" id="cedula" class="mt-1 block w-full rounded-md border-gray-300 border p-2 shadow-sm" required>
                </div>

                <div>
                    <label for="comentario" class="block text-sm font-medium text-gray-700">Comentarios / Observaciones</label>
                    <textarea name="comentario" id="comentario" rows="3" class="mt-1 block w-full rounded-md border-gray-300 border p-2 shadow-sm"></textarea>
                </div>

                <button type="submit" id="btn-submit-faker" class="bg-blue-600 hover:bg-blue-700 text-white font-bold py-2 px-4 rounded">
                    Enviar Formulario
                </button>
            </form>
            <div id="form-response" class="mt-4 p-4 hidden rounded bg-green-100 text-green-800"></div>
        </section>

        <!-- SECCIÓN 3: ACCIONES DINÁMICAS Y ESTADOS HTTP -->
        <section>
            <h2 class="text-xl font-semibold mb-4 text-gray-700">3. Simulación de Estados de Red y DOM</h2>
            <div class="flex gap-4">
                <button id="btn-delay" onclick="simularCarga()" class="bg-purple-600 text-white px-4 py-2 rounded">
                    Simular Carga Diferida (2s)
                </button>
                <!-- 🟢 Corregido: apunta a qa.api.error -->
                <a href="{{ route('qa.api.error', 500) }}" id="btn-error-500" class="bg-red-600 text-white px-4 py-2 rounded">
                    Probar Error 500
                </a>
            </div>
            <div id="loading-spinner" class="mt-4 hidden text-gray-600">Cargando elemento dinámico...</div>
        </section>
    </div>

    <script>
        // Manejador del formulario vía AJAX optimizado con manejo de errores
        document.getElementById('qa-faker-form').addEventListener('submit', async function(e) {
            e.preventDefault();
            const resDiv = document.getElementById('form-response');
            
            try {
                const formData = new FormData(this);
                const response = await fetch(this.action, {
                    method: 'POST',
                    headers: { 
                        'X-CSRF-TOKEN': '{{ csrf_token() }}',
                        'Accept': 'application/json' // 🟢 Asegura respuesta JSON desde Laravel
                    },
                    body: formData
                });
                
                const data = await response.json();
                resDiv.innerText = JSON.stringify(data, null, 2);
            } catch (err) {
                resDiv.innerText = JSON.stringify({ status: 'error', message: 'Error procesando la solicitud' });
            } finally {
                resDiv.classList.remove('hidden'); // 🟢 Garantiza la visibilidad para Playwright
            }
        });

        function simularCarga() {
            document.getElementById('loading-spinner').classList.remove('hidden');
            setTimeout(() => {
                document.getElementById('loading-spinner').innerText = "¡Elemento asíncrono cargado con éxito!";
            }, 2000);
        }
    </script>
</body>
</html>