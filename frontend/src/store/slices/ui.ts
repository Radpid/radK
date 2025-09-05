import { createSlice, PayloadAction } from "@reduxjs/toolkit";

type UIState = {
  theme: "medical" | "dark";
};

const initialState: UIState = {
  theme: "medical",
};

const uiSlice = createSlice({
  name: "ui",
  initialState,
  reducers: {
    setTheme(state, action: PayloadAction<UIState["theme"]>) {
      state.theme = action.payload;
    },
  },
});

export const { setTheme } = uiSlice.actions;
export default uiSlice.reducer;
