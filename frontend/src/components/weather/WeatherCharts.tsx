import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { DailyForecastItem, HourlyTrendPoint } from "../../types/weather";

interface WeatherChartsProps {
  daily: DailyForecastItem[];
  hourly: HourlyTrendPoint[];
}

export function WeatherCharts({ daily, hourly }: WeatherChartsProps) {
  const dailyData = daily.map((d) => ({
    day: d.date.slice(5),
    maxTemp: d.temperature_2m_max,
    minTemp: d.temperature_2m_min,
    rainMm: d.precipitation_sum,
    rainProb: d.precipitation_probability_max,
  }));

  const hourlyData = hourly.slice(0, 24).map((h) => ({
    hour: h.time.slice(11, 16),
    temp: h.temperature_2m,
    humidity: h.relative_humidity_2m,
  }));

  return (
    <div className="grid gap-6 lg:grid-cols-2">
      <section className="card-surface p-5">
        <h3 className="text-sm font-semibold text-stone-900">7-Day Temperature Range (°C)</h3>
        <p className="text-xs text-stone-500">Daily maximum and minimum forecast temperatures.</p>
        <div className="mt-4 h-60 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={dailyData} margin={{ top: 8, right: 12, left: -16, bottom: 4 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e8efe9" />
              <XAxis dataKey="day" tick={{ fontSize: 11, fill: "#526058" }} />
              <YAxis tick={{ fontSize: 11, fill: "#526058" }} />
              <Tooltip contentStyle={{ borderRadius: "0.75rem", fontSize: "12px" }} />
              <Legend wrapperStyle={{ fontSize: "12px" }} />
              <Line type="monotone" dataKey="maxTemp" name="Max °C" stroke="#b45309" strokeWidth={2} />
              <Line type="monotone" dataKey="minTemp" name="Min °C" stroke="#216345" strokeWidth={2} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </section>

      <section className="card-surface p-5">
        <h3 className="text-sm font-semibold text-stone-900">7-Day Rainfall Amount (mm)</h3>
        <p className="text-xs text-stone-500">
          Actual forecast precipitation sum (distinct from precipitation probability %).
        </p>
        <div className="mt-4 h-60 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={dailyData} margin={{ top: 8, right: 12, left: -16, bottom: 4 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e8efe9" vertical={false} />
              <XAxis dataKey="day" tick={{ fontSize: 11, fill: "#526058" }} />
              <YAxis tick={{ fontSize: 11, fill: "#526058" }} />
              <Tooltip contentStyle={{ borderRadius: "0.75rem", fontSize: "12px" }} />
              <Legend wrapperStyle={{ fontSize: "12px" }} />
              <Bar dataKey="rainMm" name="Rainfall (mm)" fill="#0284c7" radius={[6, 6, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </section>

      {hourlyData.length > 0 && (
        <section className="card-surface p-5 lg:col-span-2">
          <h3 className="text-sm font-semibold text-stone-900">
            Next 24 Hours — Relative Humidity (%) &amp; Temperature (°C)
          </h3>
          <p className="text-xs text-stone-500">
            Hourly Open-Meteo trend data for monitoring warm/humid windows.
          </p>
          <div className="mt-4 h-60 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={hourlyData} margin={{ top: 8, right: 12, left: -16, bottom: 4 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e8efe9" />
                <XAxis dataKey="hour" tick={{ fontSize: 11, fill: "#526058" }} />
                <YAxis yAxisId="left" domain={[0, 100]} tick={{ fontSize: 11, fill: "#526058" }} />
                <YAxis yAxisId="right" orientation="right" tick={{ fontSize: 11, fill: "#526058" }} />
                <Tooltip contentStyle={{ borderRadius: "0.75rem", fontSize: "12px" }} />
                <Legend wrapperStyle={{ fontSize: "12px" }} />
                <Line
                  yAxisId="left"
                  type="monotone"
                  dataKey="humidity"
                  name="Humidity %"
                  stroke="#0284c7"
                  strokeWidth={2}
                  dot={false}
                />
                <Line
                  yAxisId="right"
                  type="monotone"
                  dataKey="temp"
                  name="Temp °C"
                  stroke="#216345"
                  strokeWidth={2}
                  dot={false}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </section>
      )}
    </div>
  );
}
