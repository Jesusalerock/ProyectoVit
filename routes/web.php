<?php

use Illuminate\Support\Facades\Route;
use App\Http\Controllers\QaTestController;

Route::get('/', function () {
    return view('welcome');
});

if (app()->environment('local', 'testing')) {
    Route::prefix('qa-sandbox')->group(function () {
        Route::get('/', [QaTestController::class, 'index'])->name('qa.index');
        Route::post('/submit', [QaTestController::class, 'store'])->name('qa.store');

        // Endpoints saludables (PASS)
        Route::get('/api/users/{id}', [QaTestController::class, 'getUser'])->name('qa.api.user');
        Route::get('/api/db-check', [QaTestController::class, 'checkDatabaseIntegration'])->name('qa.api.db');

        // Endpoints con fallos forzados (FAIL para testing de fallos)
        Route::get('/api/users-broken/{id}', [QaTestController::class, 'getUserBrokenContract']);
        Route::get('/api/db-check-error', [QaTestController::class, 'checkDatabaseIntegrationError']);

        // 🟢 Ruta de simulación de error HTTP (resuelve el RouteNotFoundException en qa-sandbox.blade.php:84)
        Route::get('/api/error/{code?}', function ($code = 500) {
            return response()->json([
                'status' => 'FAIL',
                'message' => 'Simulación de error de servidor forzado'
            ], (int) $code);
        })->name('qa.api.error');
    });
}