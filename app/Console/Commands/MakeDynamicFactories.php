<?php

namespace App\Console\Commands;

use Illuminate\Console\Command;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Schema;
use Illuminate\Support\Str;

class MakeDynamicFactories extends Command
{
    protected $signature = 'make:dynamic-factories';
    protected $description = 'Inspecciona el esquema de PostgreSQL y genera factories de Faker para las tablas';

    protected array $ignoredTables = [
        'migrations',
        'failed_jobs',
        'password_reset_tokens',
        'sessions',
        'cache',
        'cache_locks',
        'jobs',
        'job_batches'
    ];

    public function handle(): void
    {
        $tables = Schema::getTableListing();
        $filteredTables = array_diff($tables, $this->ignoredTables);

        if (empty($filteredTables)) {
            $this->warn('No se encontraron tablas de negocio para procesar.');
            return;
        }

        foreach ($filteredTables as $table) {
            $this->generateFactoryForTable($table);
        }

        $this->info('¡Generación de factories dinámicos completada con éxito!');
    }

    protected function generateFactoryForTable(string $table): void
    {
        $columns = Schema::getColumns($table);
        $modelName = Str::studly(Str::singular($table));
        $factoryName = "{$modelName}Factory";
        $filePath = database_path("factories/{$factoryName}.php");

        $definition = [];
        foreach ($columns as $column) {
            $name = $column['name'];
            if (in_array($name, ['id', 'created_at', 'updated_at', 'deleted_at'])) {
                continue;
            }
            $type = strtolower($column['type_name'] ?? '');
            $definition[] = "            '{$name}' => " . $this->mapColumnToFaker($name, $type) . ",";
        }

        $definitionString = implode("\n", $definition);

        $stub = <<<PHP
<?php

namespace Database\Factories;

use Illuminate\Database\Eloquent\Factories\Factory;

/**
 * Factory autogenerado para la tabla '{$table}' (Actividad 2.1).
 */
class {$factoryName} extends Factory
{
    public function definition(): array
    {
        return [
{$definitionString}
        ];
    }
}
PHP;

        file_put_contents($filePath, $stub);
        $this->line("<comment>Factory generado:</comment> database/factories/{$factoryName}.php");
    }

    protected function mapColumnToFaker(string $name, string $type): string
    {
        if (Str::contains($name, 'email')) return '$this->faker->unique()->safeEmail()';
        if (Str::contains($name, 'phone')) return '$this->faker->phoneNumber()';
        if (Str::contains($name, 'name')) return '$this->faker->name()';
        if (Str::contains($name, 'address')) return '$this->faker->address()';

        return match (true) {
            Str::contains($type, ['int', 'integer']) => '$this->faker->randomNumber()',
            Str::contains($type, ['bool', 'boolean']) => '$this->faker->boolean()',
            Str::contains($type, ['text']) => '$this->faker->paragraph()',
            Str::contains($type, ['date', 'timestamp']) => '$this->faker->dateTime()',
            Str::contains($type, ['decimal', 'float', 'numeric']) => '$this->faker->randomFloat(2, 10, 1000)',
            default => '$this->faker->word()',
        };
    }
}