import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from statsmodels.tsa.arima.model import ARIMA
from sklearn.neural_network import MLPRegressor
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import mean_squared_error
import warnings
import os

warnings.filterwarnings("ignore")

# Set Page Config
st.set_page_config(
    page_title="Climate & AQI Neural Forecasting Dashboard",
    page_icon="🌡️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Premium Dark Glassmorphism Styles
st.markdown("""
    <style>
        @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@300;400;500;600;700;800&display=swap');
        
        * {
            font-family: 'Plus Jakarta Sans', sans-serif;
        }
        
        html, body, [data-testid="stAppViewContainer"] {
            background-color: #0d0f13;
            color: #f7fafc;
        }
        
        /* Glassmorphism Sidebar */
        [data-testid="stSidebar"] {
            background-color: #121620 !important;
            border-right: 1px solid rgba(255, 255, 255, 0.05);
        }
        
        /* Metric card container */
        .metric-card {
            background: rgba(22, 28, 41, 0.7);
            border-radius: 16px;
            padding: 24px;
            border: 1px solid rgba(255, 255, 255, 0.06);
            box-shadow: 0 8px 32px 0 rgba(0, 0, 0, 0.37);
            backdrop-filter: blur(8px);
            margin-bottom: 20px;
            transition: all 0.3s cubic-bezier(0.25, 0.8, 0.25, 1);
        }
        
        .metric-card:hover {
            transform: translateY(-4px);
            border-color: rgba(66, 153, 225, 0.4);
            box-shadow: 0 12px 40px 0 rgba(66, 153, 225, 0.15);
        }
        
        .metric-title {
            font-size: 13px;
            color: #a0aec0;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.8px;
        }
        
        .metric-value {
            font-size: 36px;
            font-weight: 800;
            margin: 8px 0;
            background: linear-gradient(135deg, #63b3ed, #4fd1c5);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
        }
        
        .metric-delta {
            font-size: 14px;
            font-weight: 500;
            color: #48bb78;
        }
        
        .metric-delta.error {
            color: #fc8181;
        }
        
        /* Title Gradients */
        .gradient-text {
            background: linear-gradient(135deg, #63b3ed, #4fd1c5, #b7791f);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            font-weight: 800;
        }
    </style>
""", unsafe_allow_html=True)

# Data loader functions
@st.cache_data
def load_weather_data():
    if os.path.exists("delhi_weather_final.csv"):
        df = pd.read_csv("delhi_weather_final.csv")
        df['date'] = pd.to_datetime(df['datetime_utc'], format='%Y%m%d-%H:%M', errors='coerce')
        df = df.dropna(subset=['date']).sort_values('date')
        df.set_index('date', inplace=True)
        # Resample to daily mean to speed up and stabilize live modeling
        daily_df = df.resample('D').mean(numeric_only=True).ffill()
        return daily_df
    return None

@st.cache_data
def load_aqi_data():
    if os.path.exists("air-quality-dataset/city_day.csv"):
        df = pd.read_csv("air-quality-dataset/city_day.csv")
        delhi = df[df['City'] == 'Delhi'].copy()
        delhi['Date'] = pd.to_datetime(delhi['Date'])
        delhi = delhi.sort_values('Date')
        delhi.set_index('Date', inplace=True)
        delhi['AQI'] = delhi['AQI'].bfill()
        return delhi
    return None

weather_daily = load_weather_data()
aqi_daily = load_aqi_data()

# Sidebar Navigation
with st.sidebar:
    st.markdown("<h2 class='gradient-text'>🌡️ Predictive Analytics</h2>", unsafe_allow_html=True)
    st.markdown("This dashboard demonstrates live time-series forecasting by comparing statistical and neural network models.")
    st.markdown("---")
    
    analysis_type = st.selectbox(
        "Select Parameter",
        ["🌡️ Temperature Forecasting", "💨 AQI (Air Quality Index)"]
    )
    
    st.markdown("---")
    st.markdown("### Model Details:")
    st.info(
        "📊 **ARIMA Model:**\n"
        "Classical statistical model capturing autoregressive lags and moving averages.\n\n"
        "🧠 **Neural Network (MLP):**\n"
        "Multi-Layer Perceptron neural network fitting dynamic temporal sliding windows."
    )

# Header Section
st.markdown(f"<h1 class='gradient-text'>{analysis_type} Panel</h1>", unsafe_allow_html=True)
st.markdown("Choose a reference date from the past to act as **'Today'**. The models will learn from historical values prior to that date and forecast the next **5 to 15 days**.")
st.markdown("---")

if analysis_type == "🌡️ Temperature Forecasting":
    if weather_daily is not None:
        # Date selection limits
        min_date = weather_daily.index.min().date()
        max_date = weather_daily.index.max().date() - pd.Timedelta(days=15)
        
        col_ctrl1, col_ctrl2, col_ctrl3 = st.columns(3)
        with col_ctrl1:
            selected_date = st.date_input("Select Reference Date ('Today')", value=pd.to_datetime('2015-06-01').date(), min_value=min_date, max_value=max_date)
        with col_ctrl2:
            forecast_horizon = st.slider("Select Forecast Horizon (Days)", min_value=5, max_value=15, value=10)
        with col_ctrl3:
            target_col = st.selectbox("Select Target Metric", ["_tempm", "_hum", "_pressurem"], format_func=lambda x: "Temperature (°C)" if x == "_tempm" else "Humidity (%)" if x == "_hum" else "Pressure (mbar)")
            
        target_label = "Temperature" if target_col == "_tempm" else "Humidity" if target_col == "_hum" else "Pressure"
        
        # Prepare datasets
        selected_dt = pd.to_datetime(selected_date)
        history_start = selected_dt - pd.Timedelta(days=180)
        
        # Data slices
        hist_data = weather_daily.loc[history_start:selected_dt, target_col]
        future_actuals = weather_daily.loc[selected_dt + pd.Timedelta(days=1):selected_dt + pd.Timedelta(days=forecast_horizon), target_col]
        
        # 1. Fit ARIMA live
        with st.spinner("Fitting ARIMA Model..."):
            arima_model = ARIMA(hist_data, order=(2, 1, 2))
            arima_fit = arima_model.fit()
            arima_forecast = arima_fit.forecast(steps=forecast_horizon)
            
        # 2. Fit Neural Network (MLP) live
        with st.spinner("Training Neural Network Model..."):
            scaler = StandardScaler()
            scaled_hist = scaler.fit_transform(hist_data.values.reshape(-1, 1))
            
            # Create Sliding Window features (7-day window)
            window_size = 7
            X, y = [], []
            for i in range(len(scaled_hist) - window_size):
                X.append(scaled_hist[i:i+window_size].flatten())
                y.append(scaled_hist[i+window_size].flatten())
            X, y = np.array(X), np.array(y).flatten()
            
            # Train MLP Regressor
            mlp = MLPRegressor(hidden_layer_sizes=(32, 16), activation='relu', max_iter=200, random_state=42)
            mlp.fit(X, y)
            
            # Recursive prediction loop
            curr_window = scaled_hist[-window_size:].flatten().tolist()
            mlp_forecast_scaled = []
            for _ in range(forecast_horizon):
                pred = mlp.predict([curr_window])[0]
                mlp_forecast_scaled.append(pred)
                curr_window.append(pred)
                curr_window.pop(0)
                
            mlp_forecast = scaler.inverse_transform(np.array(mlp_forecast_scaled).reshape(-1, 1)).flatten()

        # Calculate RMSE Metrics
        arima_rmse = np.sqrt(mean_squared_error(future_actuals.values, arima_forecast.values))
        mlp_rmse = np.sqrt(mean_squared_error(future_actuals.values, mlp_forecast))
        
        # Performance comparison metric cards
        col_m1, col_m2, col_m3 = st.columns(3)
        with col_m1:
            st.markdown(f"""
            <div class='metric-card'>
                <div class='metric-title'>Selected Date Value</div>
                <div class='metric-value'>{hist_data.iloc[-1]:.2f}</div>
                <div class='metric-delta'>Value as of {selected_date}</div>
            </div>
            """, unsafe_allow_html=True)
        with col_m2:
            st.markdown(f"""
            <div class='metric-card'>
                <div class='metric-title'>ARIMA Forecast RMSE</div>
                <div class='metric-value'>{arima_rmse:.3f}</div>
                <div class='metric-delta error'>Statistical Model Error</div>
            </div>
            """, unsafe_allow_html=True)
        with col_m3:
            better = mlp_rmse < arima_rmse
            delta_class = "" if better else "class='metric-delta error'"
            delta_text = "Outperforms ARIMA" if better else "Underperforms ARIMA"
            st.markdown(f"""
            <div class='metric-card'>
                <div class='metric-title'>Neural Network (MLP) RMSE</div>
                <div class='metric-value'>{mlp_rmse:.3f}</div>
                <div {delta_class}>{delta_text}</div>
            </div>
            """, unsafe_allow_html=True)

        # Plot 1: Historical context
        fig_hist = go.Figure()
        fig_hist.add_trace(go.Scatter(x=hist_data.index[-30:], y=hist_data.values[-30:], mode='lines+markers', name="Past 30 Days", line=dict(color="#63b3ed", width=2)))
        fig_hist.update_layout(
            title=f"Historical Trend leading up to 'Today' ({selected_date})",
            xaxis_title="Date",
            yaxis_title=f"{target_label} Value",
            template="plotly_dark",
            paper_bgcolor="#121620",
            plot_bgcolor="#121620"
        )
        st.plotly_chart(fig_hist, use_container_width=True)

        # Plot 2: Forecast comparison
        fig_forecast = go.Figure()
        forecast_dates = pd.date_range(start=selected_dt + pd.Timedelta(days=1), periods=forecast_horizon, freq='D')
        
        fig_forecast.add_trace(go.Scatter(x=forecast_dates, y=future_actuals.values, mode='lines+markers', name="Actual Future Outcomes", line=dict(color="#f7fafc", width=3)))
        fig_forecast.add_trace(go.Scatter(x=forecast_dates, y=arima_forecast.values, mode='lines+markers', name="ARIMA Prediction", line=dict(color="#ecc94b", width=2, dash='dash')))
        fig_forecast.add_trace(go.Scatter(x=forecast_dates, y=mlp_forecast, mode='lines+markers', name="Neural Network Prediction", line=dict(color="#9f7aea", width=2, dash='dot')))
        
        fig_forecast.update_layout(
            title=f"Predictive Tracking vs Actual Future Outcomes (Next {forecast_horizon} Days)",
            xaxis_title="Forecast Date",
            yaxis_title=f"{target_label} Value",
            template="plotly_dark",
            paper_bgcolor="#121620",
            plot_bgcolor="#121620"
        )
        st.plotly_chart(fig_forecast, use_container_width=True)
        
    else:
        st.error("Error: delhi_weather_final.csv not found in workspace.")

elif analysis_type == "💨 AQI (Air Quality Index)":
    if aqi_daily is not None:
        min_date = aqi_daily.index.min().date()
        max_date = aqi_daily.index.max().date() - pd.Timedelta(days=15)
        
        col_ctrl1, col_ctrl2 = st.columns(2)
        with col_ctrl1:
            selected_date = st.date_input("Select Reference Date ('Today')", value=pd.to_datetime('2018-11-01').date(), min_value=min_date, max_value=max_date)
        with col_ctrl2:
            forecast_horizon = st.slider("Select Forecast Horizon (Days)", min_value=5, max_value=15, value=10)
            
        selected_dt = pd.to_datetime(selected_date)
        history_start = selected_dt - pd.Timedelta(days=180)
        
        hist_data = aqi_daily.loc[history_start:selected_dt, "AQI"]
        future_actuals = aqi_daily.loc[selected_dt + pd.Timedelta(days=1):selected_dt + pd.Timedelta(days=forecast_horizon), "AQI"]
        
        # 1. Fit ARIMA live
        with st.spinner("Fitting ARIMA Model..."):
            arima_model = ARIMA(hist_data, order=(2, 1, 2))
            arima_fit = arima_model.fit()
            arima_forecast = arima_fit.forecast(steps=forecast_horizon)
            
        # 2. Fit Neural Network (MLP) live
        with st.spinner("Training Neural Network Model..."):
            scaler = StandardScaler()
            scaled_hist = scaler.fit_transform(hist_data.values.reshape(-1, 1))
            
            window_size = 7
            X, y = [], []
            for i in range(len(scaled_hist) - window_size):
                X.append(scaled_hist[i:i+window_size].flatten())
                y.append(scaled_hist[i+window_size].flatten())
            X, y = np.array(X), np.array(y).flatten()
            
            mlp = MLPRegressor(hidden_layer_sizes=(32, 16), activation='relu', max_iter=200, random_state=42)
            mlp.fit(X, y)
            
            curr_window = scaled_hist[-window_size:].flatten().tolist()
            mlp_forecast_scaled = []
            for _ in range(forecast_horizon):
                pred = mlp.predict([curr_window])[0]
                mlp_forecast_scaled.append(pred)
                curr_window.append(pred)
                curr_window.pop(0)
                
            mlp_forecast = scaler.inverse_transform(np.array(mlp_forecast_scaled).reshape(-1, 1)).flatten()

        # Calculate RMSE Metrics
        arima_rmse = np.sqrt(mean_squared_error(future_actuals.values, arima_forecast.values))
        mlp_rmse = np.sqrt(mean_squared_error(future_actuals.values, mlp_forecast))
        
        # Metric cards
        col_m1, col_m2, col_m3 = st.columns(3)
        with col_m1:
            st.markdown(f"""
            <div class='metric-card'>
                <div class='metric-title'>Selected Date AQI</div>
                <div class='metric-value'>{hist_data.iloc[-1]:.1f}</div>
                <div class='metric-delta'>Value as of {selected_date}</div>
            </div>
            """, unsafe_allow_html=True)
        with col_m2:
            st.markdown(f"""
            <div class='metric-card'>
                <div class='metric-title'>ARIMA Forecast RMSE</div>
                <div class='metric-value'>{arima_rmse:.2f}</div>
                <div class='metric-delta error'>Statistical Model Error</div>
            </div>
            """, unsafe_allow_html=True)
        with col_m3:
            better = mlp_rmse < arima_rmse
            delta_class = "" if better else "class='metric-delta error'"
            delta_text = "Outperforms ARIMA" if better else "Underperforms ARIMA"
            st.markdown(f"""
            <div class='metric-card'>
                <div class='metric-title'>Neural Network (MLP) RMSE</div>
                <div class='metric-value'>{mlp_rmse:.2f}</div>
                <div {delta_class}>{delta_text}</div>
            </div>
            """, unsafe_allow_html=True)

        # Plot 1: Historical context
        fig_hist = go.Figure()
        fig_hist.add_trace(go.Scatter(x=hist_data.index[-30:], y=hist_data.values[-30:], mode='lines+markers', name="Past 30 Days AQI", line=dict(color="#f56565", width=2)))
        fig_hist.update_layout(
            title=f"Delhi Historical AQI Trend leading up to 'Today' ({selected_date})",
            xaxis_title="Date",
            yaxis_title="AQI Value",
            template="plotly_dark",
            paper_bgcolor="#121620",
            plot_bgcolor="#121620"
        )
        st.plotly_chart(fig_hist, use_container_width=True)

        # Plot 2: Forecast comparison
        fig_forecast = go.Figure()
        forecast_dates = pd.date_range(start=selected_dt + pd.Timedelta(days=1), periods=forecast_horizon, freq='D')
        
        fig_forecast.add_trace(go.Scatter(x=forecast_dates, y=future_actuals.values, mode='lines+markers', name="Actual Future AQI Outcomes", line=dict(color="#f7fafc", width=3)))
        fig_forecast.add_trace(go.Scatter(x=forecast_dates, y=arima_forecast.values, mode='lines+markers', name="ARIMA Prediction", line=dict(color="#ecc94b", width=2, dash='dash')))
        fig_forecast.add_trace(go.Scatter(x=forecast_dates, y=mlp_forecast, mode='lines+markers', name="Neural Network Prediction", line=dict(color="#9f7aea", width=2, dash='dot')))
        
        fig_forecast.update_layout(
            title=f"Predictive AQI Tracking vs Actual Future Outcomes (Next {forecast_horizon} Days)",
            xaxis_title="Forecast Date",
            yaxis_title="AQI Value",
            template="plotly_dark",
            paper_bgcolor="#121620",
            plot_bgcolor="#121620"
        )
        st.plotly_chart(fig_forecast, use_container_width=True)
    else:
        st.error("Error: air-quality-dataset/city_day.csv not found in workspace.")
