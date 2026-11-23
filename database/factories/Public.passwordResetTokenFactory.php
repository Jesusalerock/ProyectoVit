<?php

namespace Database\Factories;

use Illuminate\Database\Eloquent\Factories\Factory;

/**
 * Factory autogenerado para la tabla 'public.password_reset_tokens' (Actividad 2.1).
 */
class Public.passwordResetTokenFactory extends Factory
{
    public function definition(): array
    {
        return [
            'email' => $this->faker->unique()->safeEmail(),
            'token' => $this->faker->word(),
        ];
    }
}