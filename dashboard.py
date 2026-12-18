import requests
import streamlit as st
import plotly.graph_objects as go
import pandas as pd
from plotly.subplots import make_subplots

from app import load_data



MONTHS = [
    "Enero",
    "Febrero",
    "Marzo",
    "Abril",
    "Mayo",
    "Junio",
    "Julio",
    "Agosto",
    "Septiembre",
    "Octubre",
    "Noviembre",
    "Diciembre",
]
CITY_COLORS = {"Madrid": "#d62728", "Londres": "#1f77b4"}
CITY_FILL_COLORS = {
    "Madrid": "rgba(214, 39, 40, 0.18)",
    "Londres": "rgba(31, 119, 180, 0.18)",
}
TEMPERATURE_AVG = "metrics.temperature.avg"
TEMPERATURE_MAX = "metrics.temperature.max"
TEMPERATURE_MIN = "metrics.temperature.min"
PRECIPITATION_AVG = "metrics.precipitation.avg"


def evolution_interpretation(data: pd.DataFrame) -> str:
    summary = data.groupby("city").agg(
        average_temperature=(TEMPERATURE_AVG, "mean"),
        average_range=("thermal_range", "mean"),
    )
    warmest_city = summary["average_temperature"].idxmax()
    widest_range_city = summary["average_range"].idxmax()
    observations = []

    for city, city_data in data.groupby("city"):
        city_data = city_data.sort_values("period")
        change = city_data[TEMPERATURE_AVG].iloc[-1] - city_data[TEMPERATURE_AVG].iloc[0]
        if change > 0.05:
            trend = f"aumentó {change:.1f} °C"
        elif change < -0.05:
            trend = f"descendió {abs(change):.1f} °C"
        else:
            trend = "se mantuvo prácticamente estable"
        observations.append(f"En {city}, la media {trend} entre el primer y el último registro")

    return (
        f"La temperatura media histórica más alta corresponde a {warmest_city} "
        f"({summary.loc[warmest_city, 'average_temperature']:.1f} °C). "
        f"{widest_range_city} presenta la mayor amplitud media entre máximas y mínimas "
        f"({summary.loc[widest_range_city, 'average_range']:.1f} °C). "
        + "; ".join(observations)
        + "."
    )


def radar_interpretation(monthly_profile: pd.DataFrame) -> str:
    city_summary = monthly_profile.groupby("city").agg(
        average_temperature=(TEMPERATURE_AVG, "mean"),
        average_precipitation=(PRECIPITATION_AVG, "mean"),
    )
    warmest_city = city_summary["average_temperature"].idxmax()
    wettest_city = city_summary["average_precipitation"].idxmax()
    observations = []

    for city, city_profile in monthly_profile.groupby("city"):
        warmest_month = city_profile.loc[city_profile[TEMPERATURE_AVG].idxmax()]
        wettest_month = city_profile.loc[city_profile[PRECIPITATION_AVG].idxmax()]
        observations.append(
            f"{city}: mes más cálido, {MONTHS[int(warmest_month['month']) - 1]} "
            f"({warmest_month[TEMPERATURE_AVG]:.1f} °C); mes más lluvioso, "
            f"{MONTHS[int(wettest_month['month']) - 1]} "
            f"({wettest_month[PRECIPITATION_AVG]:.1f} mm)"
        )

    return (
        "El radar muestra promedios históricos por mes. "
        f"{warmest_city} tiene la mayor temperatura media mensual típica "
        f"({city_summary.loc[warmest_city, 'average_temperature']:.1f} °C) y "
        f"{wettest_city} la mayor precipitación media mensual "
        f"({city_summary.loc[wettest_city, 'average_precipitation']:.1f} mm). "
        + "; ".join(observations)
        + "."
    )


st.set_page_config(page_title="Clima: Madrid y Londres", layout="wide")
st.title("Comparativa climática: Madrid y Londres")
st.caption("Temperaturas en °C y precipitación en mm, a partir de los registros históricos.")

try:
    df_total = load_data()
except (requests.exceptions.RequestException, ValueError, KeyError) as error:
    st.error(f"No se pudieron cargar los datos meteorológicos: {error}")
    st.stop()

if df_total.empty:
    st.error("La API no devolvió registros para mostrar.")
    st.stop()

df_total["period"] = pd.to_datetime(
    {"year": df_total["year"], "month": df_total["month"], "day": 1}
)
df_total = df_total.sort_values(["city", "period"])

st.subheader("1. Resumen instantáneo")
latest_by_city = (
    df_total.sort_values("period").groupby("city", as_index=False).tail(1)
)
city_columns = st.columns(len(latest_by_city))
for column, (_, latest) in zip(city_columns, latest_by_city.iterrows()):
    city = latest["city"]
    month_name = MONTHS[int(latest["month"]) - 1]
    with column:
        st.markdown(
            f'<h3 style="color: {CITY_COLORS.get(city, "#333333")}">{city}</h3>',
            unsafe_allow_html=True,
        )
        temperature_column, precipitation_column = st.columns(2)
        temperature_column.metric(
            f"Temperatura media · {month_name} {int(latest['year'])}",
            f"{latest[TEMPERATURE_AVG]:.1f} °C",
        )
        precipitation_column.metric(
            f"Precipitación · {month_name} {int(latest['year'])}",
            f"{latest[PRECIPITATION_AVG]:.1f} mm",
        )

st.subheader("2. Evolución de temperaturas: banda de rango")
st.write(
    "La banda representa el intervalo entre la temperatura mínima y máxima; "
    "la línea central muestra la temperatura media mensual."
)

range_figure = go.Figure()
for city, city_data in df_total.groupby("city"):
    color = CITY_COLORS.get(city, "#666666")
    fill_color = CITY_FILL_COLORS.get(city, "rgba(100, 100, 100, 0.18)")

    range_figure.add_trace(
        go.Scatter(
            x=city_data["period"],
            y=city_data[TEMPERATURE_MIN],
            mode="lines",
            line={"color": color, "width": 1, "dash": "dot"},
            name=f"{city} mínima",
            legendgroup=city,
            hovertemplate="%{x|%b %Y}<br>Mínima: %{y:.1f} °C<extra>" + city + "</extra>",
        )
    )
    range_figure.add_trace(
        go.Scatter(
            x=city_data["period"],
            y=city_data[TEMPERATURE_MAX],
            mode="lines",
            line={"color": color, "width": 1},
            fill="tonexty",
            fillcolor=fill_color,
            name=f"{city} máxima",
            legendgroup=city,
            hovertemplate="%{x|%b %Y}<br>Máxima: %{y:.1f} °C<extra>" + city + "</extra>",
        )
    )
    range_figure.add_trace(
        go.Scatter(
            x=city_data["period"],
            y=city_data[TEMPERATURE_AVG],
            mode="lines",
            line={"color": color, "width": 2.5},
            name=f"{city} media",
            legendgroup=city,
            hovertemplate="%{x|%b %Y}<br>Media: %{y:.1f} °C<extra>" + city + "</extra>",
        )
    )

range_figure.update_layout(
    xaxis_title="Fecha",
    yaxis_title="Temperatura (°C)",
    hovermode="x unified",
    legend_title="Ciudad y medida",
    margin={"t": 30},
)
st.plotly_chart(range_figure, width="stretch")
st.markdown(evolution_interpretation(df_total))

st.subheader("3. Perfil climático mensual: gráfico de radar")
st.write(
    "Cada eje representa un mes. Los valores son promedios históricos de temperatura "
    "y precipitación; se muestran en radares separados para respetar sus distintas unidades."
)

monthly_profile = (
    df_total.groupby(["city", "month"], as_index=False)[
        [TEMPERATURE_AVG, PRECIPITATION_AVG]
    ]
    .mean()
)
radar_figure = make_subplots(
    rows=1,
    cols=2,
    specs=[[{"type": "polar"}, {"type": "polar"}]],
    subplot_titles=("Temperatura media (°C)", "Precipitación media (mm)"),
    horizontal_spacing=0.12,
)

for city, city_profile in monthly_profile.groupby("city"):
    city_profile = city_profile.set_index("month").reindex(range(1, 13))
    theta = MONTHS + [MONTHS[0]]
    color = CITY_COLORS.get(city, "#666666")

    temperature_values = city_profile[TEMPERATURE_AVG].tolist()
    radar_figure.add_trace(
        go.Scatterpolar(
            r=temperature_values + [temperature_values[0]],
            theta=theta,
            mode="lines+markers",
            fill="toself",
            name=city,
            legendgroup=city,
            line={"color": color},
        ),
        row=1,
        col=1,
    )

    precipitation_values = city_profile[PRECIPITATION_AVG].tolist()
    radar_figure.add_trace(
        go.Scatterpolar(
            r=precipitation_values + [precipitation_values[0]],
            theta=theta,
            mode="lines+markers",
            fill="toself",
            name=city,
            legendgroup=city,
            showlegend=False,
            line={"color": color},
        ),
        row=1,
        col=2,
    )

radar_figure.update_layout(
    height=650,
    legend_title="Ciudad",
    margin={"t": 80, "b": 30},
    polar={"angularaxis": {"direction": "clockwise"}, "radialaxis": {"showline": True}},
    polar2={"angularaxis": {"direction": "clockwise"}, "radialaxis": {"showline": True}},
)
st.plotly_chart(radar_figure, width="stretch")
st.markdown(radar_interpretation(monthly_profile))
