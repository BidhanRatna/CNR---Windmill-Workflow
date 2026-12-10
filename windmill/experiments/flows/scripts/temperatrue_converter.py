def main(temperature: float, scale: str = "C") -> dict:

    scale = scale.upper()

    if scale == "C":
        # Convert C to F
        converted = (temperature * 9/5) + 32
        target_scale = "F"
    elif scale == "F":
        # Convert F to C
        converted = (temperature - 32) * 5/9
        target_scale = "C"
    else:
        return {"error": "Invalid scale. Please use 'C' or 'F'."}

    return {
        "status": "success",
        "original_temp": f"{temperature}°{scale}",
        "converted_temp": f"{round(converted, 2)}°{target_scale}",
        "raw_converted": round(converted, 2)

    }
