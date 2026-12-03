// Attaches the SVA checkers to img_proc_top without changing any RTL.
// Port names are the top-level ports from the Technical Specification.

// Input stream (s_axis): protocol rules only
bind img_proc_top axis_checker u_in_chk (
  .aclk(aclk), .aresetn(aresetn),
  .tdata(s_axis_tdata), .tuser(s_axis_tuser), .tlast(s_axis_tlast),
  .tvalid(s_axis_tvalid), .tready(s_axis_tready)
);

// Output stream (m_axis): protocol rules
bind img_proc_top axis_checker u_out_chk (
  .aclk(aclk), .aresetn(aresetn),
  .tdata(m_axis_tdata), .tuser(m_axis_tuser), .tlast(m_axis_tlast),
  .tvalid(m_axis_tvalid), .tready(m_axis_tready)
);

// Output stream (m_axis): framing, 65,536 transfers per frame
bind img_proc_top axis_frame_checker u_out_frame_chk (
  .aclk(aclk), .aresetn(aresetn),
  .tuser(m_axis_tuser), .tlast(m_axis_tlast),
  .tvalid(m_axis_tvalid), .tready(m_axis_tready)
);
