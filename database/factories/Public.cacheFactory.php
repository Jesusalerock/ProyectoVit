<?php

namespace Database\Factories;

use Illuminate\Database\Eloquent\Factories\Factory;

/**
 * Factory autogenerado para la tabla 'public.cache' (Actividad 2.1).
 */
class Public.cacheFactory extends Factory
{
    public function definition(): array
    {
        return [
            'key' => $this->faker->word(),
            'value' => $this->faker->paragraph(),
            'expiration' => $this->faker->randomNumber(),
        ];
    }
}