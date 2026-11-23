<?php

namespace Database\Factories;

use Illuminate\Database\Eloquent\Factories\Factory;

/**
 * Factory autogenerado para la tabla 'public.failed_jobs' (Actividad 2.1).
 */
class Public.failedJobFactory extends Factory
{
    public function definition(): array
    {
        return [
            'uuid' => $this->faker->word(),
            'connection' => $this->faker->word(),
            'queue' => $this->faker->word(),
            'payload' => $this->faker->paragraph(),
            'exception' => $this->faker->paragraph(),
            'failed_at' => $this->faker->dateTime(),
        ];
    }
}