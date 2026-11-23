<?php

namespace Database\Factories;

use Illuminate\Database\Eloquent\Factories\Factory;

/**
 * Factory autogenerado para la tabla 'public.cache_locks' (Actividad 2.1).
 */
class Public.cacheLockFactory extends Factory
{
    public function definition(): array
    {
        return [
            'key' => $this->faker->word(),
            'owner' => $this->faker->word(),
            'expiration' => $this->faker->randomNumber(),
        ];
    }
}