<?php

namespace Database\Factories;

use Illuminate\Database\Eloquent\Factories\Factory;

/**
 * Factory autogenerado para la tabla 'public.users' (Actividad 2.1).
 */
class Public.userFactory extends Factory
{
    public function definition(): array
    {
        return [
            'name' => $this->faker->name(),
            'email' => $this->faker->unique()->safeEmail(),
            'email_verified_at' => $this->faker->unique()->safeEmail(),
            'password' => $this->faker->word(),
            'remember_token' => $this->faker->word(),
        ];
    }
}