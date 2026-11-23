<?php

namespace Database\Factories;

use Illuminate\Database\Eloquent\Factories\Factory;

/**
 * Factory autogenerado para la tabla 'public.migrations' (Actividad 2.1).
 */
class Public.migrationFactory extends Factory
{
    public function definition(): array
    {
        return [
            'migration' => $this->faker->word(),
            'batch' => $this->faker->randomNumber(),
        ];
    }
}