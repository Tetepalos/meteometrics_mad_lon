import pandas as pd
import requests


URLS = {
    "Madrid": "https://meteometrics.rlopez.org/clean-historical-data/MAD",
    "Londres": "https://meteometrics.rlopez.org/clean-historical-data/LON",
}


def fetch_city_data(city: str, url: str) -> pd.DataFrame:
    response = requests.get(url, timeout=30)
    response.raise_for_status()
    city_data = pd.json_normalize(response.json())
    city_data["city"] = city
    return city_data


def convert_units(data: pd.DataFrame) -> pd.DataFrame:
    temperature_columns = [
        "metrics.temperature.max",
        "metrics.temperature.avg",
        "metrics.temperature.min",
    ]

    # Convierte solo las filas en Fahrenheit: °C = (°F - 32) × 5/9.
    fahrenheit_rows = data["metrics.temperature.unit"].eq("F")
    data.loc[fahrenheit_rows, temperature_columns] = (
        data.loc[fahrenheit_rows, temperature_columns] - 32
    ) * (5 / 9)

    # Convierte pulgadas a milímetros; una pulgada equivale a 25,4 mm.
    inches_rows = data["metrics.precipitation.unit"].eq("inches")
    data.loc[inches_rows, "metrics.precipitation.avg"] = (
        data.loc[inches_rows, "metrics.precipitation.avg"] * 25.4
    )

    # Actualiza las etiquetas para que describan los valores convertidos.
    data.loc[fahrenheit_rows, "metrics.temperature.unit"] = "C"
    data.loc[inches_rows, "metrics.precipitation.unit"] = "mm"
    return data


def enrich_data(data: pd.DataFrame) -> pd.DataFrame:
    # Ordena los meses para que la suma acumulada siga el calendario.
    data = data.sort_values(["city", "year", "month"]).reset_index(drop=True)

    # La oscilación térmica es la diferencia entre máxima y mínima.
    data["thermal_range"] = (
        data["metrics.temperature.max"] - data["metrics.temperature.min"]
    )

    # Reinicia la acumulación en cada combinación de ciudad y año.
    data["cumulative_rain_year"] = data.groupby(["city", "year"])[
        "metrics.precipitation.avg"
    ].cumsum()

    # Evita infinitos: el índice queda indefinido (NaN) si no hubo lluvia.
    monthly_rain = data["metrics.precipitation.avg"]
    data["kpi.heat_stress_index"] = data["metrics.temperature.max"].div(
        monthly_rain.where(monthly_rain.ne(0))
    )

    # Estandariza la temperatura media usando el historial de cada ciudad.
    average_temperature = data["metrics.temperature.avg"]
    city_groups = data.groupby("city")["metrics.temperature.avg"]
    historical_mean = city_groups.transform("mean")
    historical_std = city_groups.transform("std", ddof=0)
    data["kpi.temp_zscore"] = (
        average_temperature - historical_mean
    ).div(historical_std.where(historical_std.ne(0)))

    return data


def load_data() -> pd.DataFrame:
    city_dataframes = [
        fetch_city_data(city, url)
        for city, url in URLS.items()
    ]
    df_total = convert_units(pd.concat(city_dataframes, ignore_index=True))
    return enrich_data(df_total)


def main() -> None:
    try:
        print(load_data())
    except requests.exceptions.RequestException as error:
        print(f"Error en la petición: {error}")


if __name__ == "__main__":
    main()
