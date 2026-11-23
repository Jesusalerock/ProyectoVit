<?php

namespace App\Http\Controllers;

use Illuminate\Http\Request;
use Illuminate\Support\Facades\DB;

class QaTestController extends Controller
{
    public function index()
    {
        return view('qa-sandbox');
    }

    public function store(Request $request)
    {
        $validated = $request->validate([
            'nombre' => 'required|string|max:255',
            'email' => 'required|email',
            'telefono' => 'required|string',
            'cedula' => 'required|string',
            'comentario' => 'nullable|string',
        ]);

        return response()->json([
            'status' => 'success',
            'message' => 'Datos procesados correctamente con Faker',
            'data_received' => $validated
        ], 200);
    }

    // 🟢 ENDPOINTS SALUDABLES (Responden PASS para la app normal)
    public function getUser($id)
    {
        return response()->json([
            'id' => (int) $id,
            'nombre' => 'Jesús Gómez',
            'email' => 'admin@empresa.com',
            'rol' => 'QA Lead',
            'activo' => true
        ], 200);
    }

    public function checkDatabaseIntegration()
    {
        try {
            DB::connection()->getPdo(); // Conexión real exitosa
            return response()->json(['status' => 'PASS', 'db' => 'PostgreSQL Connected'], 200);
        } catch (\Exception $e) {
            return response()->json(['status' => 'FAIL', 'error' => $e->getMessage()], 500);
        }
    }

    // 🔴 ENDPOINTS CON FALLOS FORZADOS (Responden FAIL solo para la vista Sandbox)
    public function getUserBrokenContract($id)
    {
        return response()->json([
            'user_code' => "ERR-INVALID-ID",
            'data' => null
        ], 500);
    }

    public function checkDatabaseIntegrationError()
    {
        try {
            DB::table('tabla_inexistente_para_prueba_qa')->get();
            return response()->json(['status' => 'PASS'], 200);
        } catch (\Exception $e) {
            return response()->json([
                'status' => 'FAIL',
                'error_driver' => 'PostgreSQL Query Execution Error',
                'mensaje' => $e->getMessage()
            ], 500);
        }
    }
}