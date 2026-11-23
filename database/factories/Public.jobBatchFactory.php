<?php

namespace Database\Factories;

use Illuminate\Database\Eloquent\Factories\Factory;

/**
 * Factory autogenerado para la tabla 'public.job_batches' (Actividad 2.1).
 */
class Public.jobBatchFactory extends Factory
{
    public function definition(): array
    {
        return [
            'name' => $this->faker->name(),
            'total_jobs' => $this->faker->randomNumber(),
            'pending_jobs' => $this->faker->randomNumber(),
            'failed_jobs' => $this->faker->randomNumber(),
            'failed_job_ids' => $this->faker->paragraph(),
            'options' => $this->faker->paragraph(),
            'cancelled_at' => $this->faker->randomNumber(),
            'finished_at' => $this->faker->randomNumber(),
        ];
    }
}