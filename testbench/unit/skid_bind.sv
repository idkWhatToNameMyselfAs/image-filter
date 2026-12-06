// Attaches the AXI4-Stream checker to axis_skid, for the assertion proof test.
bind axis_skid axis_checker u_in_chk (
  .aclk(aclk), .aresetn(aresetn),
  .tdata(s_axis_tdata), .tuser(s_axis_tuser), .tlast(s_axis_tlast),
  .tvalid(s_axis_tvalid), .tready(s_axis_tready)
);

bind axis_skid axis_checker u_out_chk (
  .aclk(aclk), .aresetn(aresetn),
  .tdata(m_axis_tdata), .tuser(m_axis_tuser), .tlast(m_axis_tlast),
  .tvalid(m_axis_tvalid), .tready(m_axis_tready)
);
