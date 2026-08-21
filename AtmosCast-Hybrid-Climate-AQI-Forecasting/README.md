# AtmosCast: Hybrid Climate & AQI Forecasting System

AtmosCast is a hybrid predictive dashboard that forecasts climate variables (Temperature, Humidity, Pressure) and the Air Quality Index (AQI). The system compares classical statistical time-series models (**ARIMA / SARIMAX**) with modern artificial neural networks (**MLP / LSTM**) using dynamic backtesting.

It provides an interactive, production-grade interface built with **Streamlit** and **Plotly**, allowing users to evaluate prediction error (RMSE) in real time against actual historical data.

---

## 🌟 Key Features

* **Dual Forecasting Tracks:** Dedicated modeling modules for climate metrics (temperature, humidity, pressure) and regional Air Quality Index (AQI).
* **Live Dynamic Training:** Fits ARIMA/SARIMAX statistical benchmarks and Multi-Layer Perceptron (MLP) Neural Networks on-the-fly when variables change.
* **Interactive Backtesting:** Select any historical date to act as "Today", split dataset timelines, and forecast 5 to 15 days out, directly comparing model predictions with actual outcomes.
* **Modern Visualization:** Fully customized dark-mode interface featuring glassmorphic components and dynamic Plotly tracking charts.

---

## 🛠️ Technology Stack

* **Frontend Dashboard:** [Streamlit](https://streamlit.io/) (Headless server deployment, interactive UI widgets)
* **Interactive Visualizations:** [Plotly](https://plotly.com/) (Dynamic graph objects with confidence intervals)
* **Statistical Forecasting:** [Statsmodels](https://www.statsmodels.org/) (ARIMA / SARIMAX engines)
* **Machine Learning & Neural Networks:** [Scikit-Learn](https://scikit-learn.org/) (Multi-Layer Perceptron, Standard Scaler, RMSE evaluation metrics)
* **Data Processing:** [Pandas](https://pandas.pydata.org/), [NumPy](https://numpy.org/) (Daily mean resampling, backward fill interpolation)

---

## 📊 Models Implemented

### 1. ARIMA / SARIMA (Statistical Baseline)
* Captures linear correlations, moving averages, and seasonal patterns from raw historical observations.
* Model Orders configured: `ARIMA(2, 1, 2)` and `SARIMAX(1, 1, 1)x(1, 0, 0, 7)`.

### 2. Multi-Layer Perceptron (Neural Network)
* Designed as a feedforward neural regressor with hidden structures `(32, 16)` and Rectified Linear Unit (`ReLU`) activations.
* Preprocesses input features into a 7-day sliding window of historical sequences to forecast recursive steps.

---

## 🚀 How to Run the Project Locally

### 1. Install Dependencies
Ensure you have Python 3.10+ installed. Install the required python libraries:
```bash
pip install streamlit pandas numpy statsmodels scikit-learn plotly
```

### 2. Launch the Application
Run the Streamlit app from the project root folder:
```bash
streamlit run app.py
```

### 3. View the Dashboard
Open your local web browser and navigate to:
```
http://localhost:8501
```

---

## 📁 Repository Structure

```
├── Docs/
│   └── Documentation.md                   # Technical design documentation
├── air-quality-dataset/
│   └── city_day.csv                       # CPCB India daily AQI records
├── Weather_Forecast_LSTM.ipynb            # LSTM temperature analysis notebook
├── Weather_Forecast_Parameter-Temperature.ipynb # ARIMA temperature baseline notebook
├── rnn-lstm-model-AQI-forecasting.ipynb   # RNN AQI analysis notebook
├── sarima-model-AQI-forecasting.ipynb     # SARIMA AQI baseline notebook
├── delhi_weather_final.csv                # Delhi 20-year climate dataset
├── app.py                                 # Main Streamlit web dashboard source
├── .gitignore                             # Version control exclusion file
└── README.md                              # Project handbook
```
