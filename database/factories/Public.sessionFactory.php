<?php

namespace Database\Factories;

use Illuminate\Database\Eloquent\Factories\Factory;

/**
 * Factory autogenerado para la tabla 'public.sessions' (Actividad 2.1).
 */
class Public.sessionFactory extends Factory
{
    public function definition(): array
    {
        return [
            'user_id' => $this->faker->randomNumber(),
            'ip_address' => $this->faker->address(),
            'user_agent' => $this->faker->paragraph(),
            'payload' => $this->faker->paragraph(),
            'last_activity' => $this->faker->randomNumber(),
        ];
    }
}