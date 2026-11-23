<?php

namespace Database\Factories;

use Illuminate\Database\Eloquent\Factories\Factory;

/**
 * Factory autogenerado para la tabla 'public.jobs' (Actividad 2.1).
 */
class Public.jobFactory extends Factory
{
    public function definition(): array
    {
        return [
            'queue' => $this->faker->word(),
            'payload' => $this->faker->paragraph(),
            'attempts' => $this->faker->randomNumber(),
            'reserved_at' => $this->faker->randomNumber(),
            'available_at' => $this->faker->randomNumber(),
        ];
    }
}