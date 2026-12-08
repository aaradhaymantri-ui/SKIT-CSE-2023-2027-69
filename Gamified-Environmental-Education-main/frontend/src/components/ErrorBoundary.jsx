import React from "react";
import ServerError from "../pages/ServerError";

export default class ErrorBoundary extends React.Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false };
  }

  static getDerivedStateFromError() {
    return { hasError: true };
  }

  componentDidCatch(error) {
    console.error("Unhandled UI error caught by ErrorBoundary:", error);
  }

  render() {
    if (this.state.hasError) {
      return <ServerError onReset={() => this.setState({ hasError: false })} />;
    }
    return this.props.children;
  }
}
